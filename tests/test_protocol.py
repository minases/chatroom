"""protocol.py 的单元测试：编码、解码、分帧、错误处理。"""

from __future__ import annotations

import json
import unittest

from protocol import (
    DEFAULT_HISTORY_LIMIT,
    ERROR_CODES,
    MAX_FRAME_BYTES,
    BadFrame,
    FrameDecoder,
    FrameTooLarge,
    decode_line,
    encode_frame,
    make_error,
    make_frame,
)


class EncodeFrameTests(unittest.TestCase):
    def test_roundtrip_chinese(self) -> None:
        payload = {"type": "room_msg", "content": "大家好，这是中文"}
        data = encode_frame(payload)
        self.assertEqual(decode_line(data), payload)

    def test_chinese_not_ascii_escaped(self) -> None:
        data = encode_frame({"type": "room_msg", "content": "你好"})
        self.assertIn("你好".encode("utf-8"), data)
        self.assertNotIn(b"\\u4f60", data)

    def test_ends_with_single_newline(self) -> None:
        data = encode_frame({"type": "ping"})
        self.assertTrue(data.endswith(b"\n"))
        self.assertFalse(data.endswith(b"\n\n"))
        self.assertNotIn(b"\n", data[:-1])

    def test_compact_separators(self) -> None:
        data = encode_frame({"type": "ping", "rid": "1"})
        self.assertNotIn(b", ", data)
        self.assertNotIn(b": ", data)

    def test_oversized_encode_raises(self) -> None:
        with self.assertRaises(FrameTooLarge):
            encode_frame({"type": "room_msg", "content": "x" * (MAX_FRAME_BYTES + 1)})

    def test_non_dict_raises(self) -> None:
        with self.assertRaises(BadFrame):
            encode_frame(["not", "a", "dict"])  # type: ignore[arg-type]

    def test_nested_values_preserved(self) -> None:
        payload = {
            "type": "room_list_ok",
            "rid": "7",
            "rooms": [{"name": "lobby", "members": 2}],
            "ok": True,
        }
        self.assertEqual(decode_line(encode_frame(payload)), payload)


class DecodeLineTests(unittest.TestCase):
    def test_empty_line_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b"\n")

    def test_whitespace_only_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b"   \n")

    def test_invalid_json_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b"not json at all\n")

    def test_top_level_array_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b'[{"type":"ping"}]\n')

    def test_missing_type_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b'{"content":"hi"}\n')

    def test_type_not_string_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b'{"type":123}\n')

    def test_blank_type_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b'{"type":"   "}\n')

    def test_non_utf8_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b'{"type":"ping","content":"\xff\xfe"}\n')

    def test_crlf_tolerated(self) -> None:
        self.assertEqual(decode_line(b'{"type":"ping"}\r\n'), {"type": "ping"})

    def test_surrounding_whitespace_ok(self) -> None:
        self.assertEqual(decode_line(b'  {"type":"ping"}  \n'), {"type": "ping"})

    def test_embedded_newline_in_value(self) -> None:
        raw = json.dumps({"type": "room_msg", "content": "第一行\n第二行"}).encode()
        self.assertEqual(decode_line(raw + b"\n")["content"], "第一行\n第二行")


class FrameDecoderTests(unittest.TestCase):
    def test_single_frame(self) -> None:
        decoder = FrameDecoder()
        frames = decoder.feed(encode_frame({"type": "ping"}))
        self.assertEqual(frames, [{"type": "ping"}])
        self.assertEqual(decoder.pending_bytes, 0)

    def test_multiple_frames_in_one_chunk(self) -> None:
        decoder = FrameDecoder()
        chunk = encode_frame({"type": "a"}) + encode_frame({"type": "b"})
        self.assertEqual([f["type"] for f in decoder.feed(chunk)], ["a", "b"])

    def test_partial_frame_across_chunks(self) -> None:
        decoder = FrameDecoder()
        data = encode_frame({"type": "room_msg", "content": "你好世界"})
        cut = len(data) // 2
        self.assertEqual(decoder.feed(data[:cut]), [])
        self.assertGreater(decoder.pending_bytes, 0)
        self.assertEqual(decoder.feed(data[cut:])[0]["content"], "你好世界")
        self.assertEqual(decoder.pending_bytes, 0)

    def test_mixed_complete_and_partial(self) -> None:
        decoder = FrameDecoder()
        full = encode_frame({"type": "a"})
        partial = encode_frame({"type": "b"})[:5]
        self.assertEqual([f["type"] for f in decoder.feed(full + partial)], ["a"])
        rest = encode_frame({"type": "b"})[5:]
        self.assertEqual([f["type"] for f in decoder.feed(rest)], ["b"])

    def test_crlf_frames(self) -> None:
        decoder = FrameDecoder()
        frames = decoder.feed(b'{"type":"a"}\r\n{"type":"b"}\r\n')
        self.assertEqual([f["type"] for f in frames], ["a", "b"])

    def test_exact_limit_accepted(self) -> None:
        base = b'{"type":"a","content":""}'
        padding = MAX_FRAME_BYTES - len(base)
        line = b'{"type":"a","content":"' + b"x" * padding + b'"}'
        self.assertEqual(len(line), MAX_FRAME_BYTES)
        self.assertEqual(FrameDecoder().feed(line + b"\n")[0]["type"], "a")

    def test_oversized_line_with_newline_raises(self) -> None:
        line = b'{"type":"a","content":"' + b"x" * (MAX_FRAME_BYTES + 1) + b'"}\n'
        with self.assertRaises(FrameTooLarge):
            FrameDecoder().feed(line)

    def test_oversized_without_newline_raises(self) -> None:
        with self.assertRaises(FrameTooLarge):
            FrameDecoder().feed(b"x" * (MAX_FRAME_BYTES + 1))

    def test_bad_frame_propagates(self) -> None:
        with self.assertRaises(BadFrame):
            FrameDecoder().feed(b"oops\n")

    def test_empty_feed(self) -> None:
        self.assertEqual(FrameDecoder().feed(b""), [])

    def test_reset_clears_buffer(self) -> None:
        decoder = FrameDecoder()
        decoder.feed(b'{"type":"a"}')
        self.assertGreater(decoder.pending_bytes, 0)
        decoder.reset()
        self.assertEqual(decoder.pending_bytes, 0)


class ErrorFrameTests(unittest.TestCase):
    def test_make_frame_puts_type_first(self) -> None:
        payload = make_frame("ping", rid="1")
        self.assertEqual(list(payload)[0], "type")

    def test_make_error_default_message(self) -> None:
        err = make_error("ROOM_NOT_FOUND")
        self.assertEqual(err["type"], "error")
        self.assertEqual(err["code"], "ROOM_NOT_FOUND")
        self.assertEqual(err["message"], ERROR_CODES["ROOM_NOT_FOUND"])
        self.assertNotIn("rid", err)

    def test_make_error_with_rid(self) -> None:
        self.assertEqual(make_error("BAD_FRAME", rid="9")["rid"], "9")

    def test_unknown_code_fallback(self) -> None:
        self.assertEqual(make_error("SOMETHING_NEW")["message"], "未知错误")

    def test_all_error_codes_have_messages(self) -> None:
        for code, text in ERROR_CODES.items():
            self.assertTrue(text, f"{code} 缺少说明")

    def test_history_defaults_sane(self) -> None:
        self.assertGreater(DEFAULT_HISTORY_LIMIT, 0)
        self.assertLessEqual(DEFAULT_HISTORY_LIMIT, 100)


if __name__ == "__main__":
    unittest.main()
