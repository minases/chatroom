# 数据模型

> 版本：1（2026-11-25，M0 定稿）  
> 状态：实现中；表结构变化必须修订本文件、`schema.sql` 与 `storage.py` 的迁移逻辑。

## 1. 存储选型

- SQLite 单文件 `chatroom.db`，默认位于项目根目录，可用 `--db` 覆盖。
- 开启 `journal_mode=WAL` 与 `foreign_keys=ON`。
- `Storage` 在进程内持有一个连接与一把 `RLock`，所有读写串行化；演示规模下避免多连接写锁竞争。

## 2. 表结构

### users

| 列 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | INTEGER | PK AUTOINCREMENT | 用户 ID |
| `username` | TEXT | NOT NULL, UNIQUE, COLLATE NOCASE | 账号名，登录用 |
| `nickname` | TEXT | NOT NULL, 唯一索引, COLLATE NOCASE | 展示昵称，默认等于用户名，`/nick` 可改 |
| `password_hash` | BLOB | NOT NULL | PBKDF2-HMAC-SHA256 结果 |
| `salt` | BLOB | NOT NULL | 16 字节随机盐 |
| `iterations` | INTEGER | NOT NULL | 迭代次数（当前 200000） |
| `created_at` | TEXT | NOT NULL | ISO-8601 UTC |
| `last_login_at` | TEXT | NULL | 最近登录时间 |

`COLLATE NOCASE` 只折叠 ASCII 大小写；中文、全角字符按原样比较。

### rooms

| 列 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | INTEGER | PK AUTOINCREMENT | 房间 ID |
| `name` | TEXT | NOT NULL, UNIQUE, COLLATE NOCASE | 房间名 |
| `owner_id` | INTEGER | FK → users(id) ON DELETE SET NULL | 创建者 |
| `created_at` | TEXT | NOT NULL | ISO-8601 UTC |

`lobby` 在初始化时以 `INSERT OR IGNORE` 种入，`owner_id` 为 NULL。

### room_members

| 列 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `room_id` | INTEGER | FK → rooms(id) ON DELETE CASCADE | 房间 |
| `user_id` | INTEGER | FK → users(id) ON DELETE CASCADE | 用户 |
| `joined_at` | TEXT | NOT NULL | 加入时间 |

主键 `(room_id, user_id)`，保证成员关系幂等。

### messages

| 列 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | INTEGER | PK AUTOINCREMENT | 消息 ID |
| `room_id` | INTEGER | FK → rooms(id) ON DELETE CASCADE | 房间消息必填 |
| `sender_id` | INTEGER | FK → users(id) ON DELETE SET NULL | 发送者或系统事件的操作者 |
| `kind` | TEXT | NOT NULL, CHECK IN ('room','system') | 消息类型 |
| `content` | TEXT | NOT NULL | 正文 |
| `created_at` | TEXT | NOT NULL | ISO-8601 UTC |

私聊不入库（D-010、D-011）。

### files

| 列 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | INTEGER | PK AUTOINCREMENT | 文件 ID |
| `room_id` | INTEGER | FK → rooms(id) ON DELETE CASCADE | 所属房间 |
| `sender_id` | INTEGER | FK → users(id) ON DELETE SET NULL | 上传者 |
| `original_name` | TEXT | NOT NULL | 展示文件名 |
| `stored_name` | TEXT | NOT NULL, UNIQUE | 落盘文件名（UUID 前缀 + 清理后的原名） |
| `size` | INTEGER | NOT NULL | 字节数 |
| `sha256` | TEXT | NOT NULL | 内容校验值 |
| `created_at` | TEXT | NOT NULL | ISO-8601 UTC |

文件实体存放在 `data/uploads/`，数据库只存元数据；`stored_name` 与磁盘文件一一对应。文件上限 1 MiB、每房间 100 个（D-016）。

## 3. 不变量

1. 用户名全站唯一（不区分 ASCII 大小写）。
2. 房间名全站唯一（不区分 ASCII 大小写）。
3. 每个已登录会话必须且只能位于一个房间（切换即先离开旧房间）。
4. 每个用户可同时属于多个房间的历史成员关系不保留；`room_members` 只表示“当前是否在该房间”，服务端启动时清空。
5. `messages.kind='system'` 的 `content` 由服务端生成，不接受客户端伪造。
6. 数据库中的密码只存 `password_hash`、`salt`、`iterations`，永不存明文。

## 4. 生命周期

- 启动：建表（幂等）→ 种入 `lobby` → 清空 `room_members`（成员关系只代表在线状态，上次异常退出可能残留）→ 打印数据库路径。
- 注册：插入 `users`。
- 登录：校验哈希，更新 `last_login_at`；不改变成员关系。
- 建房：插入 `rooms` 与创建者 `room_members`。
- 入房：插入 `room_members`（幂等）。
- 离房：删除 `room_members`。
- 房间消息：插入 `messages(kind='room')` 后广播。
- 系统事件：进入/离开房间时插入 `messages(kind='system')` 并广播。
- 退出/断线：服务端清理内存会话，不删除数据库记录。

## 5. 常用查询

| 用途 | SQL 要点 |
|---|---|
| 历史 | `SELECT ... FROM messages WHERE room_id=? ORDER BY id DESC LIMIT ?` 后反转为时间正序 |
| 房间列表 | `SELECT r.name, COUNT(m.user_id) FROM rooms r LEFT JOIN room_members m ON m.room_id=r.id GROUP BY r.id` |
| 成员 | `SELECT u.username FROM room_members m JOIN users u ON u.id=m.user_id WHERE m.room_id=?` |
| 登录 | `SELECT id, password_hash, salt, iterations FROM users WHERE username=?`（依赖 NOCASE） |

## 6. 迁移与兼容

- `schema_meta.version` 记录结构版本，当前为 `2`（v2 新增 `users.nickname` 与唯一索引 `ux_users_nickname`）。
- 幂等建表使用 `CREATE TABLE IF NOT EXISTS`；升级在 `storage.py` 的 `_migrate()` 中执行：
  - 旧库缺少 `nickname` 列时执行 `ALTER TABLE users ADD COLUMN nickname TEXT NOT NULL DEFAULT ''`；
  - 用 `username` 回填空昵称；
  - `CREATE UNIQUE INDEX IF NOT EXISTS ux_users_nickname ON users(nickname COLLATE NOCASE)`；
  - 更新 `schema_meta.version` 为 `2`。
- 结构升级时：新增列用 `ALTER TABLE`，并在 `storage.py` 中按版本分支执行；不得直接删除用户数据。
- 本文件与 `schema.sql` 必须保持同步，任何 DDL 变化都要在同一次提交中修改两处。
