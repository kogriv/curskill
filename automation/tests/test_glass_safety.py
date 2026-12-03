"""Чистые проверки без glass и без tesseract, кроме тоггла на пустом снимке."""
from __future__ import annotations

import io
import os
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from automation.glass_agents import (
    _ocr_name_match,
    agent_on_host,
    archive_menu_click,
    classify,
    discard_menu_click,
    foreign_name_changes,
    reply_has,
    format_settings_report,
    inventory_lines,
    settings_target_forbidden,
    composer_click,
    continue_on_this_computer,
    missing_continue_paths,
    run_on_self_hosted_click,
    convert_block_reason,
    find_anchor,
    handoff_failure,
    load_agents,
    mcp_done_pos,
    mcp_list_from_shot,
    mcp_source_toggle,
    merge_mcp_json,
    palette_is_open,
    palette_text_confirms,
    pick_handoff_agent,
    server_name_from_id,
    sidebar_row_matches,
    turn_still_planning,
    send_landed,
    send_block,
    profile_reply_status,
    REPLY_ABSENT,
    REPLY_UNNAMED,
    REPLY_NO_ASSISTANT,
    last_assistant_text,
    format_reply,
    reply_for_agent,
    reply_under_prompt,
    main,
)


def _agent(**kw):
    base = {
        "bcId": "bc-aaa",
        "name": "a",
        "usePrivateWorker": True,
        "privateWorkerDisplayName": "/data/proj @ this-host",
        "workspaceRootPath": "/data/proj",
        "createdAt": 10,
    }
    base.update(kw)
    return base


class ClassifyTests(unittest.TestCase):
    def test_environment_workspace(self):
        self.assertEqual(classify(_agent(workspaceRootPath="/workspace")), "environment")

    def test_logical_environment(self):
        a = _agent(cloudTargetKey="logicalEnvironment:abc", workspaceRootPath="/data/proj")
        self.assertEqual(classify(a), "environment")

    def test_self_hosted_on_this_machine_is_local_rc(self):
        # 01.12.2026: воркер этой машины забрал ход, ключ при этом logicalEnvironment.
        a = _agent(
            cloudTargetKey="logicalEnvironment:abc",
            workspaceRootPath="/data/pro/replan",
            privateWorkerDisplayName="/data/pro/replan @ k-99",
            privateWorkerType="my_machine",
        )
        self.assertEqual(classify(a), "local-rc")

    def test_logical_environment_workspace_stays_environment(self):
        a = _agent(
            cloudTargetKey="logicalEnvironment:abc",
            workspaceRootPath="/workspace",
            privateWorkerType="my_machine",
        )
        self.assertEqual(classify(a), "environment")

    def test_local_rc(self):
        self.assertEqual(classify(_agent()), "local-rc")


class NameMatchTests(unittest.TestCase):
    def test_one_letter_is_not_a_match(self):
        self.assertFalse(_ocr_name_match("-", "ai-agent-bridge"))
        self.assertFalse(_ocr_name_match("e", "n8n"))

    def test_n8n_and_bridge(self):
        self.assertTrue(_ocr_name_match("nan", "n8n"))
        self.assertFalse(_ocr_name_match("gn", "n8n"))
        self.assertTrue(_ocr_name_match("ai-agent-bridge", "ai-agent-bridge"))
        self.assertFalse(_ocr_name_match("bridge", "ai-agent-bridge"))


class ServerIdTests(unittest.TestCase):
    def test_user_keeps_hyphens(self):
        self.assertEqual(server_name_from_id("user-ai-agent-bridge", []), "ai-agent-bridge")
        self.assertEqual(server_name_from_id("user-mt5", []), "mt5")

    def test_project_pair(self):
        self.assertEqual(server_name_from_id("project-0-app-tool", []), "tool")

    def test_project_hyphenated_without_json_is_not_guessed(self):
        self.assertIsNone(server_name_from_id("project-0-app-long-name", []))

    def test_project_hyphenated_uses_json_name(self):
        got = server_name_from_id(
            "project-0-app-long-name", ["tool", "long-name"]
        )
        self.assertEqual(got, "long-name")


class MergeMcpTests(unittest.TestCase):
    def test_keeps_env_and_mode(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "mcp.json"
            path.write_text(
                '{"mcpServers":{"mt5":{"type":"stdio","command":"/old",'
                '"args":["a"],"env":{"TOKEN":"secret"}}}}\n',
                encoding="utf-8",
            )
            os.chmod(path, 0o600)
            merge_mcp_json(path, "mt5", command="/new", args=["b"])
            text = path.read_text(encoding="utf-8")
            self.assertIn('"TOKEN": "secret"', text)
            self.assertIn('"/new"', text)
            self.assertNotIn('"/old"', text)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertFalse(list(Path(td).glob(".mcp.json.tmp-*")))


class HandoffOkTests(unittest.TestCase):
    def test_uuid_not_the_newest(self):
        older = _agent(bcId="bc-old", createdAt=5)
        newer = _agent(
            bcId="bc-new",
            createdAt=50,
            workspaceRootPath="/workspace",
            cloudTargetKey="logicalEnvironment:x",
            privateWorkerDisplayName="",
        )
        picked = pick_handoff_agent([older, newer], 1, "old")
        self.assertEqual(picked["bcId"], "bc-old")
        self.assertIsNone(handoff_failure(picked, "/data/proj"))
        newest = pick_handoff_agent([older, newer], 1, None)
        self.assertEqual(newest["bcId"], "bc-new")
        self.assertIn("Environment", handoff_failure(newest, "/data/proj") or "")


class OtherHostTests(unittest.TestCase):
    def test_drops_other_machine(self):
        here = _agent()
        there = _agent(bcId="bc-hp", privateWorkerDisplayName="/data/proj @ other-host")
        self.assertTrue(agent_on_host(here, "this-host"))
        self.assertFalse(agent_on_host(there, "this-host"))
        self.assertTrue(agent_on_host(there, "other-host"))


class ToggleTests(unittest.TestCase):
    def test_no_label_is_not_a_click(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("нет Pillow")
        with tempfile.TemporaryDirectory() as td:
            shot = Path(td) / "blank.png"
            im = Image.new("RGB", (1200, 800), (30, 30, 30))
            for x in range(1080, 1160):
                for y in range(500, 540):
                    im.putpixel((x, y), (240, 240, 240))
            im.save(shot)
            self.assertIsNone(mcp_source_toggle(shot))


def _w(x, y, w, h, text):
    return (x, y, w, h, 90.0, text)


class FolderChipTests(unittest.TestCase):
    def _inherited(self):
        # handoff-fail-155702: имя папки вместо ветки main.
        return [
            _w(800, 482, 137, 13, "curskill-cycle-20261125"),
            _w(984, 473, 24, 29, "This"),
            _w(1017, 473, 55, 29, "Computer"),
        ]

    def test_folder_name_left_of_this_computer(self):
        self.assertEqual(find_anchor(self._inherited(), "folder-chip"), (868, 488))

    def test_main_keeps_the_old_click(self):
        words = self._inherited() + [_w(900, 480, 30, 12, "main")]
        # центр main (915, 486) + (-55, 3)
        self.assertEqual(find_anchor(words, "folder-chip"), (860, 489))

    def test_select_branch_is_not_the_folder(self):
        # 01.12.2026 h-folder-chip-125526: путь, затем чип Select branch,
        # затем This Computer. Клик по branch открывал меню Run on.
        words = [
            _w(799, 482, 100, 13, "Idata/profreplan"),
            _w(928, 482, 35, 10, "Select"),
            _w(968, 482, 40, 10, "branch"),
            _w(1055, 473, 24, 29, "This"),
            _w(1088, 473, 55, 29, "Computer"),
        ]
        self.assertEqual(find_anchor(words, "folder-chip"), (849, 488))

    def test_footer_this_computer_is_not_the_chip(self):
        words = [
            _w(606, 1045, 24, 29, "This"),
            _w(640, 1045, 55, 29, "Computer"),
            _w(800, 1045, 80, 13, "curskill-cycle-20261125"),
        ]
        self.assertIsNone(find_anchor(words, "folder-chip"))

    def test_closed_picker_has_no_result_click(self):
        self.assertIsNone(find_anchor(self._inherited(), "folder-result"))

    def test_open_result_row_is_clicked(self):
        words = self._inherited() + [_w(812, 548, 160, 16, "/tmp/curskill-pass")]
        self.assertEqual(find_anchor(words, "folder-result"), (892, 556))


class PlanningTests(unittest.TestCase):
    def test_planning_next_moves(self):
        words = [
            _w(592, 138, 60, 15, "Planning"),
            _w(659, 139, 28, 10, "next"),
            _w(693, 141, 44, 8, "moves"),
            _w(658, 1014, 65, 15, "follow-up"),
            _w(606, 1045, 24, 29, "This"),
        ]
        self.assertTrue(turn_still_planning(words))

    def test_planning_without_next_is_not_the_status(self):
        self.assertFalse(turn_still_planning([_w(592, 138, 60, 15, "Planning")]))


class ArchiveClickTests(unittest.TestCase):
    def test_chat_transcript_is_not_the_menu(self):
        words = [_w(700, 400, 60, 14, "Archive"), _w(180, 640, 50, 14, "Archive")]
        self.assertEqual(archive_menu_click(words), (205, 647))

    def test_archive_all_below_is_not_a_click(self):
        words = [
            _w(180, 640, 50, 14, "Archive"),
            _w(240, 640, 24, 14, "All"),
            _w(270, 642, 40, 14, "Below"),
        ]
        self.assertIsNone(archive_menu_click(words))


class ComposerClickTests(unittest.TestCase):
    def test_idea_in_the_transcript_loses_to_the_footer(self):
        words = [
            _w(800, 600, 40, 16, "Idea"),
            _w(606, 1045, 24, 29, "This"),
            _w(640, 1045, 55, 29, "Computer"),
        ]
        self.assertEqual(composer_click(words, "k-99"), (650, 1021))

    def test_new_chat_still_uses_idea(self):
        words = [_w(800, 600, 40, 16, "Idea")]
        self.assertEqual(composer_click(words, "k-99"), (820, 518))


class PaletteTests(unittest.TestCase):
    def test_chats_and_files_alone_are_not_the_palette(self):
        self.assertFalse(palette_is_open("All Chats Files"))

    def test_search_chats_is_the_palette(self):
        self.assertTrue(palette_is_open("Search chats"))

    def test_five_characters_do_not_confirm(self):
        self.assertFalse(palette_text_confirms("see hello there", "hello", None))

    def test_long_name_confirms(self):
        self.assertTrue(
            palette_text_confirms(
                "Ready response instruction",
                "Ready response instruction",
                None,
            )
        )


class SidebarRowTests(unittest.TestCase):
    def test_name_on_the_row(self):
        words = [_w(40, 330, 70, 14, "full-cycle")]
        self.assertTrue(sidebar_row_matches(words, 337, "full-cycle"))

    def test_truncated_last_word_matches(self):
        # Снимок rename 26.11.2026: instruction прочитано как instruc.
        words = [
            _w(41, 207, 36, 13, "Ready"),
            _w(81, 210, 54, 10, "response"),
            _w(140, 207, 40, 10, "instruc"),
            _w(195, 207, 13, 11, "2"),
        ]
        self.assertTrue(sidebar_row_matches(words, 211, "Ready response instruction"))

    def test_cut_off_title_matches_the_prefix(self):
        # _sidebar.png 01.12.2026: длинное READY обрезано до «Reply with only the wor».
        words = [
            _w(41, 207, 32, 13, "Reply"),
            _w(76, 207, 28, 13, "with"),
            _w(106, 207, 26, 13, "only"),
            _w(134, 207, 20, 13, "the"),
            _w(157, 210, 24, 13, "wor"),
        ]
        self.assertTrue(
            sidebar_row_matches(
                words, 211, "Reply with only the word READY. Do not use tools."
            )
        )

    def test_later_word_does_not_extend_a_cut_title(self):
        words = [
            _w(41, 207, 32, 13, "Reply"),
            _w(76, 207, 28, 13, "with"),
            _w(106, 207, 26, 13, "only"),
            _w(140, 207, 36, 13, "tools"),
        ]
        self.assertFalse(
            sidebar_row_matches(
                words, 211, "Reply with only the word READY. Do not use tools."
            )
        )

    def test_one_word_is_not_the_whole_name(self):
        words = [_w(41, 207, 36, 13, "Ready")]
        self.assertFalse(sidebar_row_matches(words, 211, "Ready response instruction"))

    def test_other_row_does_not_match(self):
        words = [_w(40, 200, 70, 14, "cur-mql")]
        self.assertFalse(sidebar_row_matches(words, 337, "full-cycle"))


class LoadAgentsTests(unittest.TestCase):
    def test_two_keys_are_both_read(self):
        import sqlite3
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "state.vscdb"
            con = sqlite3.connect(db)
            con.execute("create table ItemTable (key text, value text)")
            con.execute(
                "insert into ItemTable values (?, ?)",
                ("cloudAgentRepository.agents", '[{"bcId":"bc-aaa","name":"one"}]'),
            )
            con.execute(
                "insert into ItemTable values (?, ?)",
                ("cloudAgentRepository.agents.2", '[{"bcId":"bc-bbb","name":"two"}]'),
            )
            con.commit()
            con.close()
            got = {a["bcId"] for a in load_agents(db)}
            self.assertEqual(got, {"bc-aaa", "bc-bbb"})


class McpModeTests(unittest.TestCase):
    def test_new_file_is_0600_and_existing_mode_stays(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "mcp.json"
            merge_mcp_json(path, "demo", command="echo")
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
            os.chmod(path, 0o640)
            merge_mcp_json(path, "demo", command="echo")
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o640)


class FolderSearchTests(unittest.TestCase):
    def test_truncated_environments_still_finds_the_field(self):
        # Снимок h-picker-103429.png: repos стало «re|», environments — «environmer».
        words = [
            _w(831, 519, 39, 10, "Search"),
            _w(881, 523, 5, 3, "re|"),
            _w(954, 522, 64, 7, "environmer"),
        ]
        self.assertEqual(find_anchor(words, "folder-search"), (986, 525))

    def test_pasted_path_in_the_search_field_is_not_the_result(self):
        # h-filtered-103601: путь в поле поиска на y=515, строка результата на y=562.
        words = [
            _w(800, 482, 137, 13, "curskill-cycle-20261125"),
            _w(984, 473, 24, 29, "This"),
            _w(1017, 473, 55, 29, "Computer"),
            _w(807, 518, 93, 14, "Q_Ampreurskil"),
            _w(924, 515, 96, 18, "iscard-20261126,"),
            _w(830, 562, 187, 13, "Amp/curskill-discard-20261126"),
        ]
        self.assertEqual(find_anchor(words, "folder-result"), (923, 568))


class InventoryTests(unittest.TestCase):
    def test_four_kinds_and_a_draft(self):
        agents = [
            _agent(bcId="bc-rc", name="rc", status=1),
            _agent(
                bcId="bc-env",
                name="env",
                workspaceRootPath="/workspace",
                cloudTargetKey="logicalEnvironment:x",
                usePrivateWorker=False,
                privateWorkerDisplayName="",
                status=0,
            ),
            _agent(
                bcId="bc-inc",
                name="inc",
                usePrivateWorker=True,
                privateWorkerDisplayName="",
                workspaceRootPath="",
                status=0,
            ),
            {"bcId": "bc-old", "name": "old", "isArchived": True},
        ]
        lines = inventory_lines(agents, "11111111-1111-4111-8111-111111111111")
        text = "\n".join(lines)
        self.assertIn("bc-rc\trc\t/data/proj\tlocal-rc\t1\t", text)
        self.assertIn("\tenvironment\t", text)
        self.assertIn("\tprivate-incomplete\t", text)
        self.assertIn("11111111-1111-4111-8111-111111111111\t\t\tlocal-draft\t?\t", text)
        self.assertNotIn("bc-old", text)

    def test_selected_row_is_not_a_second_draft(self):
        agents = [_agent()]
        lines = inventory_lines(agents, "bc-aaa")
        self.assertEqual(len(lines), 1)

    def test_foreign_rename_ignores_the_new_id(self):
        before = "bc-keep\told\t/data/a\tlocal-rc\t0\t/data/a @ h\nbc-new\tready\t/tmp/x\tlocal-rc\t0\t"
        after = "bc-keep\told\t/data/a\tlocal-rc\t0\t/data/a @ h\nbc-new\trenamed\t/tmp/x\tlocal-rc\t0\t"
        self.assertEqual(foreign_name_changes(before, after, "bc-new"), [])
        after_bad = "bc-keep\tother\t/data/a\tlocal-rc\t0\t/data/a @ h\n"
        self.assertEqual(
            foreign_name_changes(before, after_bad, "bc-new"),
            ["bc-keep\told\tother"],
        )


class DiscardClickTests(unittest.TestCase):
    def test_discard_in_the_menu(self):
        words = [_w(120, 400, 60, 14, "Discard")]
        self.assertEqual(discard_menu_click(words), (150, 407))

    def test_archive_is_not_discard(self):
        words = [_w(120, 400, 60, 14, "Archive"), _w(120, 430, 40, 14, "All"), _w(170, 430, 50, 14, "Below")]
        self.assertIsNone(discard_menu_click(words))

    def test_discard_in_the_transcript_is_ignored(self):
        words = [_w(800, 400, 60, 14, "Discard")]
        self.assertIsNone(discard_menu_click(words))


class McpPanelTests(unittest.TestCase):
    def test_known_name_without_a_status_word_is_unknown(self):
        words = [(777, 444, 81, 13, 90.0, "curskill-probe")]
        with tempfile.TemporaryDirectory() as d:
            shot = Path(d) / "mcp.png"
            shot.write_bytes(b"")
            with patch("automation.glass_agents.ocr_words", return_value=words):
                rows = mcp_list_from_shot(shot, ["curskill-probe"])
        self.assertEqual(rows[0]["name"], "curskill-probe")
        self.assertEqual(rows[0]["status"], "unknown")

    def test_light_dialog_off_toggle_is_the_gray_pill(self):
        from PIL import Image

        im = Image.new("RGB", (1920, 1080), (151, 151, 151))
        for y in range(400, 700):
            for x in range(760, 1160):
                im.putpixel((x, y), (246, 246, 246))
        for y in range(506, 526):
            for x in range(1099, 1131):
                im.putpixel((x, y), (220, 220, 220))
        words = [(859, 523, 45, 9, 90.0, "imepjson")]
        with tempfile.TemporaryDirectory() as d:
            shot = Path(d) / "cfg.png"
            im.save(shot)
            with patch("automation.glass_agents.ocr_words", return_value=words):
                hit = mcp_source_toggle(shot)
        self.assertEqual(hit, ("off", 1114, 515))

    def test_black_done_button_beside_reload(self):
        from PIL import Image

        im = Image.new("RGB", (1920, 1080), (246, 246, 246))
        for y in range(667, 695):
            for x in range(1089, 1143):
                im.putpixel((x, y), (20, 20, 20))
        words = [(805, 676, 40, 10, 90.0, "Reload")]
        with tempfile.TemporaryDirectory() as d:
            shot = Path(d) / "cfg.png"
            im.save(shot)
            with patch("automation.glass_agents.ocr_words", return_value=words):
                hit = mcp_done_pos(shot)
        self.assertEqual(hit, (1115, 680))

    def test_prompt_word_is_not_the_reply(self):
        # _mcp-ready.png: просьба справа содержит MCP-SEEN, ответ слева — MCP-MISSING.
        words = [
            _w(892, 311, 70, 12, "MCP-SEEN."),
            _w(472, 359, 80, 12, "MCP-MISSING."),
            _w(307, 558, 90, 14, "MCP-MISSING"),
        ]
        self.assertFalse(reply_has(words, "MCP-SEEN"))
        self.assertTrue(reply_has(words, "MCP-MISSING"))

    def test_long_prompt_bubble_is_not_the_reply(self):
        # 26.11.2026 11:37: хвост просьбы MCP-MISSING на x=472, не ответ.
        words = [
            _w(892, 403, 75, 12, "MCP-SEEN."),
            _w(472, 451, 101, 12, "MCP-MISSING."),
            _w(337, 535, 40, 14, "probe"),
            _w(606, 536, 153, 14, "curskill_probe_ping"),
        ]
        self.assertFalse(reply_has(words, "MCP-MISSING"))
        self.assertFalse(reply_has(words, "MCP-SEEN"))
        self.assertTrue(reply_has(words, "curskill_probe_ping"))

    def test_sidebar_accepts_one_substituted_letter(self):
        words = [_w(41, 210, 70, 13, "mep-seen"), _w(41, 240, 60, 13, "mep-e2e")]
        self.assertTrue(sidebar_row_matches(words, 216, "mcp-seen"))
        self.assertFalse(sidebar_row_matches(words, 246, "mcp-seen"))


class SettingsReportTests(unittest.TestCase):
    def test_labels_for_the_required_rows(self):
        merged = {
            "remote_control": ("on", "Connected"),
            "self_hosted_workers": ("on", ""),
            "new_messages": ("queue", ""),
            "run_mode": ("auto", ""),
            "read_access": ("on", ""),
            "file_deletion_protection": ("on", ""),
            "external_file_protection": ("on", ""),
            "web_search": ("on", ""),
            "wait_mcp_auth": ("off", ""),
            "computer_use_apps": ("none", "No always-allowed apps"),
            "legacy_terminal": ("off", ""),
        }
        text = "\n".join(format_settings_report(merged))
        for label in (
            "Remote Control\ton\tConnected",
            "self-hosted workers\ton\t",
            "New Messages\tqueue\t",
            "Run Mode\tauto\t",
            "Read Access\ton\t",
            "File-Deletion Protection\ton\t",
            "External-File Protection\ton\t",
            "Web Search\ton\t",
            "Wait for MCP Authentication\toff\t",
            "Computer Use\tnone\tNo always-allowed apps",
            "Legacy Terminal\toff\t",
        ):
            self.assertIn(label, text)

    def test_unregister_and_cloud_are_forbidden_targets(self):
        self.assertTrue(
            settings_target_forbidden([_w(80, 240, 80, 14, "Unregister")], 120, 247, "settings-item")
        )
        self.assertTrue(
            settings_target_forbidden([_w(80, 200, 40, 14, "Cloud")], 100, 207, "agents-nav")
        )
        self.assertFalse(
            settings_target_forbidden([_w(40, 200, 50, 14, "Agents")], 65, 207, "agents-nav")
        )


class ProbeServerTests(unittest.TestCase):
    def test_tool_call_writes_the_token(self):
        import json
        import subprocess

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "token"
            proc = subprocess.Popen(
                ["python3", "automation/mcp_probe.py", str(out)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            )
            assert proc.stdin and proc.stdout

            def send(payload: dict) -> dict:
                proc.stdin.write(json.dumps(payload).encode() + b"\n")
                proc.stdin.flush()
                return json.loads(proc.stdout.readline())

            try:
                init = send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
                self.assertEqual(init["result"]["serverInfo"]["name"], "curskill-probe")
                listed = send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
                self.assertEqual(listed["result"]["tools"][0]["name"], "curskill_probe_ping")
                called = send(
                    {
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {"name": "curskill_probe_ping", "arguments": {}},
                    }
                )
                token = called["result"]["content"][0]["text"]
                self.assertRegex(token, r"^probe-ok-[0-9a-f]{16}$")
                self.assertEqual(out.read_text(encoding="utf-8").strip(), token)
            finally:
                if proc.stdin:
                    proc.stdin.close()
                proc.kill()
                proc.wait(timeout=5)

    def test_content_length_request_gets_a_json_line(self):
        import json
        import subprocess

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "token"
            proc = subprocess.Popen(
                ["python3", "automation/mcp_probe.py", str(out)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            )
            assert proc.stdin and proc.stdout
            body = json.dumps(
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
            ).encode()
            try:
                proc.stdin.write(f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
                proc.stdin.flush()
                reply = json.loads(proc.stdout.readline())
                self.assertEqual(reply["result"]["serverInfo"]["name"], "curskill-probe")
            finally:
                if proc.stdin:
                    proc.stdin.close()
                proc.kill()
                proc.wait(timeout=5)


# Слова h-continue-on-104644.png, 01.12.2026 10:46 (+07), низ экрана.
# Старый якорь Worker в подписи футера — (896, 1025). Строка меню выше.
_CONTINUE_ON_104644 = [
    (704, 920, 24, 10, 97, "This"),
    (737, 910, 56, 30, 96, "Computer"),
    (705, 938, 95, 13, 57, "~/projects/replan"),
    (705, 970, 33, 10, 95, "Cloud"),
    (705, 988, 74, 13, 66, "kogrivireplan"),
    (704, 1019, 24, 10, 95, "This"),
    (732, 1020, 61, 12, 93, "Computer"),
    (797, 1019, 72, 12, 60, "(Self-Hosted"),
    (873, 1019, 47, 12, 94, "Worker)"),
    (685, 1045, 28, 29, 97, "This"),
    (721, 1045, 56, 29, 93, "Computer"),
]


class ContinueOnTests(unittest.TestCase):
    def test_footer_worker_is_still_the_old_anchor(self):
        self.assertEqual(find_anchor(_CONTINUE_ON_104644, "convert-self-hosted"), (896, 1025))

    def test_other_clone_is_not_a_click(self):
        with patch("automation.glass_agents.os.path.isdir", return_value=True):
            self.assertIsNone(
                continue_on_this_computer(_CONTINUE_ON_104644, "/data/pro/replan")
            )

    def test_deleted_clone_is_not_a_click_and_not_the_worker_word(self):
        # 01.12.2026, h-continue-on-121052: ~/projects/replan уже удалён, Cloud на месте.
        with patch("automation.glass_agents.os.path.isdir", return_value=False):
            self.assertIsNone(
                continue_on_this_computer(_CONTINUE_ON_104644, "/data/pro/replan")
            )
            paths = missing_continue_paths(_CONTINUE_ON_104644)
        self.assertTrue(paths)
        self.assertTrue(paths[0].endswith("/projects/replan"))

    def test_shifted_menu_still_reports_the_deleted_path(self):
        # Правая панель: This около x=418, порог x>500 эту строку не видел.
        words = [
            (418, 920, 24, 10, 97, "This"),
            (446, 920, 56, 10, 96, "Computer"),
            (418, 938, 120, 13, 90, "~/projects/replan"),
            (418, 970, 40, 10, 90, "Cloud"),
            (418, 988, 80, 10, 90, "kogriv/replan"),
        ]
        with patch("automation.glass_agents.os.path.isdir", return_value=False):
            self.assertIsNone(continue_on_this_computer(words, "/data/pro/replan"))
            paths = missing_continue_paths(words)
        self.assertTrue(paths)
        self.assertTrue(paths[0].endswith("/projects/replan"))

    def test_run_on_clicks_this_computer_of_the_hosted_row(self):
        words = [
            (955, 547, 40, 12, 90, "Cloud"),
            (955, 577, 24, 12, 90, "This"),
            (983, 577, 61, 12, 90, "Computer"),
            (955, 607, 24, 12, 90, "This"),
            (983, 608, 61, 12, 90, "Computer"),
            (1048, 607, 72, 12, 90, "(Self-Hosted"),
            (1124, 607, 47, 12, 90, "Worker)"),
            (685, 1045, 28, 29, 97, "This"),
            (721, 1045, 56, 29, 93, "Computer"),
            (797, 1041, 47, 12, 94, "Worker)"),
        ]
        self.assertEqual(run_on_self_hosted_click(words), (999, 613))

    def test_run_on_ignores_the_footer_caption(self):
        words = [
            (685, 1045, 28, 29, 97, "This"),
            (721, 1045, 56, 29, 93, "Computer"),
            (797, 1041, 47, 12, 94, "Worker)"),
        ]
        self.assertIsNone(run_on_self_hosted_click(words))

    def test_matching_home_clone_clicks_the_menu_row(self):
        with patch("automation.glass_agents.os.path.isdir", return_value=True):
            pos = continue_on_this_computer(_CONTINUE_ON_104644, "/home/k/projects/replan")
            self.assertEqual(pos, (748, 925))
            self.assertNotEqual(pos, (896, 1025))

    def test_split_path_tokens_still_match(self):
        words = [
            (704, 920, 24, 10, 97, "This"),
            (737, 910, 56, 30, 96, "Computer"),
            (705, 938, 40, 13, 90, "/tmp/"),
            (750, 938, 120, 13, 90, "curskill-bl084"),
            (873, 1019, 47, 12, 94, "Worker)"),
        ]
        with patch("automation.glass_agents.os.path.isdir", return_value=True):
            self.assertEqual(
                continue_on_this_computer(words, "/tmp/curskill-bl084"),
                (748, 925),
            )

    def test_requested_path_on_the_row_is_the_click(self):
        words = [
            (704, 920, 24, 10, 97, "This"),
            (737, 910, 56, 30, 96, "Computer"),
            (705, 938, 140, 13, 90, "/tmp/curskill-bl084"),
            (704, 1019, 24, 10, 95, "This"),
            (732, 1020, 61, 12, 93, "Computer"),
            (873, 1019, 47, 12, 94, "Worker)"),
        ]
        with patch("automation.glass_agents.os.path.isdir", return_value=True):
            self.assertEqual(
                continue_on_this_computer(words, "/tmp/curskill-bl084"),
                (748, 925),
            )

    def test_private_worker_toast_does_not_stop_the_wait(self):
        # h-wait-10-111945.png: «Selected private worker is not available… disconnected.»
        words = [
            (591, 893, 22, 12, 90, "Bad"),
            (618, 894, 48, 12, 90, "Request"),
            (645, 916, 41, 12, 90, "private"),
            (690, 914, 42, 12, 90, "worker"),
            (772, 914, 56, 12, 90, "available."),
            (874, 914, 28, 12, 90, "have"),
            (906, 914, 82, 12, 90, "disconnected."),
        ]
        self.assertIsNone(convert_block_reason(words))

    def test_worker_disconnected_stops_without_a_button(self):
        words = [
            (590, 909, 40, 12, 90, "Worker"),
            (639, 909, 90, 12, 90, "Disconnected"),
            (1276, 954, 30, 12, 90, "Retry"),
        ]
        self.assertEqual(convert_block_reason(words), "worker-disconnected")

    def test_set_up_environment_stops(self):
        words = [
            (592, 139, 50, 12, 90, "Setting"),
            (668, 139, 80, 12, 90, "environment"),
            (610, 972, 24, 12, 90, "Set"),
            (652, 972, 80, 12, 90, "Environment"),
        ]
        self.assertIn(
            convert_block_reason(words),
            {"setting-up-environment", "set-up-environment"},
        )

    def test_thinking_means_the_turn_is_not_done(self):
        words = [
            (700, 180, 60, 12, 90, "Thinking"),
            (640, 1014, 80, 12, 90, "follow-up"),
            (606, 1045, 24, 12, 90, "This"),
        ]
        self.assertTrue(turn_still_planning(words))

    def test_plain_footer_is_not_a_block(self):
        self.assertIsNone(convert_block_reason(_CONTINUE_ON_104644))

    def test_only_this_computer_row_clicks_the_words_not_worker(self):
        # h-continue-on-111526.png, папка без GitHub-remote.
        words = [
            (598, 990, 50, 9, 96, "Continue"),
            (652, 992, 13, 7, 96, "on"),
            (621, 1019, 24, 10, 96, "This"),
            (649, 1020, 61, 12, 92, "Computer"),
            (714, 1019, 29, 12, 73, "(Self-"),
            (746, 1019, 40, 10, 73, "Hosted"),
            (790, 1019, 47, 12, 91, "Worker)"),
            (606, 1045, 24, 29, 95, "This"),
            (639, 1045, 56, 29, 93, "Computer"),
        ]
        pos = continue_on_this_computer(words, "/tmp/curskill-bl084-20261201")
        self.assertEqual(pos, (665, 1025))
        self.assertNotEqual(find_anchor(words, "convert-self-hosted"), pos)


class SendLandedTests(unittest.TestCase):
    def test_same_stamp_while_running_is_not_a_new_turn(self):
        row = {"lastMessageActivityAtMs": 100, "updatedAt": 100, "status": 1}
        self.assertFalse(send_landed(row, dict(row)))

    def test_later_stamp_is_a_new_turn(self):
        before = {"lastMessageActivityAtMs": 100, "status": 2}
        after = {"lastMessageActivityAtMs": 180, "status": 1}
        self.assertTrue(send_landed(before, after))

    def test_missing_stamp_that_appears_is_a_new_turn(self):
        self.assertTrue(send_landed({"status": 2}, {"lastMessageActivityAtMs": 5}))
        self.assertTrue(send_landed({"lastMessageActivityAtMs": "-"}, {"lastMessageActivityAtMs": "5"}))

    def test_updated_at_alone_is_not_a_new_turn(self):
        before = {"lastMessageActivityAtMs": 100, "updatedAt": 100, "status": 1}
        after = {"lastMessageActivityAtMs": 100, "updatedAt": 250, "status": 1}
        self.assertFalse(send_landed(before, after))

    def test_empty_after_is_not_a_new_turn(self):
        self.assertFalse(send_landed({"lastMessageActivityAtMs": 100}, {"lastMessageActivityAtMs": None}))


class SendBlockTests(unittest.TestCase):
    def test_target_already_running_blocks_itself(self):
        agents = [
            {"bcId": "bc-self", "status": 1, "privateWorkerId": "w", "isArchived": False},
            {"bcId": "bc-other", "status": 2, "privateWorkerId": "w", "isArchived": False},
        ]
        self.assertEqual(send_block(agents, "bc-self"), ("self", "bc-self"))

    def test_other_live_tab_on_the_same_worker_blocks(self):
        agents = [
            {"bcId": "bc-target", "status": 3, "privateWorkerId": "w", "isArchived": False},
            {"bcId": "bc-busy", "status": 1, "privateWorkerId": "w", "isArchived": False},
        ]
        self.assertEqual(send_block(agents, "bc-target"), ("other", "bc-busy"))

    def test_another_worker_does_not_block(self):
        agents = [
            {"bcId": "bc-target", "status": 3, "privateWorkerId": "w1", "isArchived": False},
            {"bcId": "bc-busy", "status": 1, "privateWorkerId": "w2", "isArchived": False},
        ]
        self.assertIsNone(send_block(agents, "bc-target"))

    def test_archived_and_killed_neighbours_do_not_block(self):
        agents = [
            {"bcId": "bc-target", "status": 3, "privateWorkerId": "w", "isArchived": False},
            {"bcId": "bc-arch", "status": 1, "privateWorkerId": "w", "isArchived": True},
            {"bcId": "bc-dead", "status": 1, "privateWorkerId": "w", "isKilled": True},
        ]
        self.assertIsNone(send_block(agents, "bc-target"))


class ReplyStatusTests(unittest.TestCase):
    def _db(self, directory: Path, key: str, value: str) -> Path:
        db = directory / "state.vscdb"
        con = sqlite3.connect(db)
        con.execute("create table cursorDiskKV (key text, value text)")
        con.execute("create table remoteAgentHeaders (sessionId text, value text)")
        con.execute("create table composerHeaders (composerId text, value text)")
        con.execute("insert into cursorDiskKV values (?, ?)", (key, value))
        con.commit()
        con.close()
        return db

    def test_absent_reply_does_not_print_stored_text(self):
        with tempfile.TemporaryDirectory() as raw:
            db = self._db(Path(raw), "bubble-local", "SECRET-REPLY")
            code, text = profile_reply_status(db, "bc-2a154065-8d7c-4ca6-a739-c44c0bcc7156")
        self.assertEqual(code, 3)
        self.assertEqual(text, REPLY_ABSENT)
        self.assertNotIn("SECRET-REPLY", text)

    def test_unnamed_key_does_not_print_its_value(self):
        with tempfile.TemporaryDirectory() as raw:
            db = self._db(Path(raw), "note-2a154065-8d7c-4ca6-a739-c44c0bcc7156", "SECRET-REPLY")
            code, text = profile_reply_status(db, "bc-2a154065-8d7c-4ca6-a739-c44c0bcc7156")
        self.assertEqual(code, 3)
        self.assertEqual(text, REPLY_UNNAMED)
        self.assertNotIn("SECRET-REPLY", text)

    def test_reply_command_uses_the_absent_phrase(self):
        with tempfile.TemporaryDirectory() as raw:
            db = self._db(Path(raw), "bubble-local", "SECRET-REPLY")
            agent = {"bcId": "bc-abc", "name": "n"}
            buf = io.StringIO()
            with patch("automation.glass_agents.load_agents", return_value=[agent]), patch(
                "automation.glass_agents.DB", db
            ), redirect_stdout(buf):
                code = main(["ga", "reply", "--id", "bc-abc"])
        self.assertEqual(code, 3)
        self.assertEqual(buf.getvalue().strip(), REPLY_ABSENT)
        self.assertNotIn("SECRET-REPLY", buf.getvalue())


class IndexedReplyTests(unittest.TestCase):
    def test_last_assistant_segment_keeps_paragraphs(self):
        body = "user:\nвопрос\n\nassistant:\nпервый абзац\n\nвторой абзац\n\nassistant:\nитог"
        self.assertEqual(last_assistant_text(body), "итог")
        self.assertEqual(
            last_assistant_text("assistant:\nпервый абзац\n\nвторой абзац"),
            "первый абзац\n\nвторой абзац",
        )

    def test_user_text_is_not_the_reply(self):
        self.assertIsNone(last_assistant_text("user:\ntoken=usersecret"))

    def test_secrets_are_masked_and_the_print_is_capped(self):
        self.assertEqual(format_reply("видно token=abc конец"), "видно *** конец")
        capped = format_reply("a" * 5000)
        self.assertTrue(capped.endswith("\n…"))
        self.assertLessEqual(len(capped), 4000 + 2)

    def _search_db(self, directory: Path, body: str) -> Path:
        state = directory / "state.vscdb"
        state.write_bytes(b"")
        search = directory / "conversation-search.db"
        con = sqlite3.connect(search)
        con.execute(
            "create table conversations (fts_rowid integer, source text, id text, updated_at integer)"
        )
        con.execute("create table conversation_fts_content (id integer, c1 text)")
        con.execute(
            "insert into conversations values (1, 'cloud-cache', 'bc-abc', 10)"
        )
        con.execute("insert into conversation_fts_content values (1, ?)", (body,))
        con.commit()
        con.close()
        return state

    def test_reply_prints_the_assistant_segment_only(self):
        with tempfile.TemporaryDirectory() as raw:
            state = self._search_db(
                Path(raw),
                "user:\ntoken=usersecret\n\nassistant:\nготово token=abc",
            )
            code, text = reply_for_agent(state, "bc-abc")
        self.assertEqual(code, 0)
        self.assertEqual(text, "готово ***")
        self.assertNotIn("usersecret", text)

    def test_body_without_assistant_exits_3(self):
        with tempfile.TemporaryDirectory() as raw:
            state = self._search_db(Path(raw), "user:\nтолько вопрос")
            code, text = reply_for_agent(state, "bc-abc")
        self.assertEqual(code, 3)
        self.assertEqual(text, REPLY_NO_ASSISTANT)


class ScreenReplyTests(unittest.TestCase):
    def test_reply_is_the_line_under_the_prompt(self):
        prompt = (
            "Это проверка канала. Ничего в репозитории не меняй. "
            "Инструменты не вызывай. Ответь ровно одним словом: pong"
        )
        lines = [
            (360, "Согласованной очереди больше нет. Новую работу не начинаю."),
            (450, "Это проверка канала. Ничего в репозитории не меняй. Инструменты не вызывай."),
            (486, "Ответь ровно одним словом: pong"),
            (522, "Worked for 145"),
            (576, "pong"),
            (594, "& ФО"),
            (612, "19mago"),
            (630, "justnow"),
            (648, "таю 5"),
            (972, "Set Environment"),
        ]
        self.assertEqual(reply_under_prompt(lines, prompt), "pong")

    def test_no_reply_until_a_line_appears_under_the_prompt(self):
        prompt = "Это проверка канала. Ничего в репозитории не меняй. Инструменты не вызывай."
        lines = [
            (360, "Согласованной очереди больше нет."),
            (450, "Это проверка канала. Ничего в репозитории не меняй. Инструменты не вызывай."),
            (522, "Worked for 1s"),
        ]
        self.assertIsNone(reply_under_prompt(lines, prompt))


if __name__ == "__main__":
    unittest.main()
