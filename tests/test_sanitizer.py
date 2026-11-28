"""Unit tests for data_shield_mcp.sanitizer."""

from __future__ import annotations

import unittest

from data_shield_mcp.sanitizer import MAX_STREAM_CHARS, sanitize_outputs


class TestSanitizer(unittest.TestCase):
    def test_stream_truncation(self) -> None:
        long_text = "x" * (MAX_STREAM_CHARS + 200)
        res = sanitize_outputs([{"output_type": "stream", "name": "stdout", "text": long_text}])
        self.assertIn("truncado: 200 caracteres restantes", res)

    def test_rich_plot_and_widget_filtering(self) -> None:
        out = sanitize_outputs([
            {"output_type": "display_data", "data": {"image/png": "iVBORw0KGgoAAA...", "text/plain": "<Figure>"}}
        ])
        self.assertEqual(out, "[Gráfico renderizado localmente]")

        widget = sanitize_outputs([
            {"output_type": "display_data", "data": {"application/vnd.jupyter.widget-view+json": {"model_id": "1"}}}
        ])
        self.assertEqual(widget, "[Gráfico renderizado localmente]")

    def test_dataframe_head_tail_truncation(self) -> None:
        rows = ["   col_a  col_b"] + [f"{i:>5}    val_{i}" for i in range(30)]
        res = sanitize_outputs([
            {
                "output_type": "execute_result",
                "data": {"text/html": "<table>...</table>", "text/plain": "\n".join(rows)},
            }
        ])
        self.assertIn("filas omitidas", res)
        self.assertIn("val_0", res)
        self.assertIn("val_29", res)

    def test_error_scrubs_ansi_and_user_paths(self) -> None:
        err = sanitize_outputs([
            {
                "output_type": "error",
                "ename": "FileNotFoundError",
                "evalue": "missing",
                "traceback": ["\x1b[31mFile \"/home/alice/project/run.py\", line 1\x1b[0m"],
            }
        ])
        self.assertNotIn("\x1b[", err)
        self.assertNotIn("/home/alice/", err)
        self.assertIn("~/project/run.py", err)


if __name__ == "__main__":
    unittest.main()
