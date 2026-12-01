"""Behavior checks for the dryvist-guardrails Hermes plugin."""

from __future__ import annotations

from collections.abc import Callable
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch

PLUGIN_DIR = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("dryvist_guardrails", PLUGIN_DIR / "__init__.py")
assert SPEC is not None and SPEC.loader is not None
guardrails = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guardrails)


class GuardrailTests(unittest.TestCase):
    def call_with_flag(self, flag: str, tool_name: str, args: dict[str, str] | None) -> object:
        with patch.dict(os.environ, {guardrails._GITHUB_READONLY_ENV: flag}):
            return guardrails._on_pre_tool_call(tool_name, args)

    def test_transform_leaves_preface_when_switch_is_unset(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            result = guardrails._on_transform_llm_output(
                'Found 6 issues.\n{"status": "ok"}'
            )
        self.assertIsNone(result)

    def test_transform_keeps_final_json_object_when_enabled(self) -> None:
        with patch.dict(os.environ, {guardrails._CLERK_ENVELOPE_ENV: "1"}):
            result = guardrails._on_transform_llm_output(
                'Found 6 issues.\n{"status": "ok"}'
            )
        self.assertEqual(result, '{"status": "ok"}')

    def test_transform_leaves_single_json_line_unchanged(self) -> None:
        with patch.dict(os.environ, {guardrails._CLERK_ENVELOPE_ENV: "1"}):
            result = guardrails._on_transform_llm_output('{"status": "ok"}')
        self.assertIsNone(result)

    def test_transform_leaves_non_json_final_line_unchanged(self) -> None:
        with patch.dict(os.environ, {guardrails._CLERK_ENVELOPE_ENV: "1"}):
            result = guardrails._on_transform_llm_output("Done.\nAll good")
        self.assertIsNone(result)

    def test_transform_leaves_json_array_final_line_unchanged(self) -> None:
        with patch.dict(os.environ, {guardrails._CLERK_ENVELOPE_ENV: "1"}):
            result = guardrails._on_transform_llm_output("Here:\n[1, 2]")
        self.assertIsNone(result)

    def test_transform_leaves_non_string_response_unchanged(self) -> None:
        with patch.dict(os.environ, {guardrails._CLERK_ENVELOPE_ENV: "1"}):
            result = guardrails._on_transform_llm_output(None)
        self.assertIsNone(result)

    def test_registers_both_hooks(self) -> None:
        hooks: dict[str, Callable[..., object]] = {}

        class HookContext:
            def register_hook(self, name: str, callback: Callable[..., object]) -> None:
                hooks[name] = callback

        guardrails.register(HookContext())
        self.assertEqual(set(hooks), {"pre_tool_call", "transform_llm_output"})

    def test_pre_tool_call_blocks_without_tools_override_capability(self) -> None:
        hooks: dict[str, Callable[..., object]] = {}

        class HookContext:
            def register_hook(self, name: str, callback: Callable[..., object]) -> None:
                hooks[name] = callback

            def has_capability(self, capability: str) -> bool:
                raise AssertionError(f"unexpected capability request: {capability}")

        guardrails.register(HookContext())
        # Hermes v0.22.5 consumes this action/message pair as a block directive.
        result = hooks["pre_tool_call"](
            "ha_call_service", {"domain": "light", "service": "turn_on"}
        )

        self.assertEqual(result, {
            "action": "block",
            "message": "Home Assistant control is read-only except notifications.",
        })

    def test_blocks_home_assistant_control(self) -> None:
        result = guardrails._on_pre_tool_call(
            "ha_call_service", {"domain": "light", "service": "turn_on"}
        )
        self.assertEqual(result["action"], "block")
        self.assertIn("read-only except notifications", result["message"])

    def test_allows_home_assistant_notify(self) -> None:
        self.assertIsNone(
            guardrails._on_pre_tool_call(
                "ha_call_service", {"domain": "notify", "service": "mobile_app_x"}
            )
        )

    def test_allows_non_home_assistant_tool(self) -> None:
        self.assertIsNone(
            self.call_with_flag("true", "web_search", {"query": "gh pr create"})
        )

    def test_blocks_github_write_commands_when_enabled(self) -> None:
        for command in (
            "gh pr create --title test",
            "gh api repos/x/y -X POST",
            "gh api repos/x/y -f state=open",
            "git push origin HEAD",
            "git -C repo push origin HEAD",
            "git --git-dir=/x/.git push",
        ):
            with self.subTest(command=command):
                result = self.call_with_flag("1", "terminal", {"command": command})
                self.assertEqual(result["action"], "block")

    def test_allows_reads_and_git_status(self) -> None:
        for command in (
            "gh api repos/x/y",
            "gh api repos/x/y -X GET -f per_page=10",
            "git status",
            "git -C repo status",
        ):
            with self.subTest(command=command):
                self.assertIsNone(self.call_with_flag("true", "terminal", {"command": command}))

    def test_blocks_code_execution_writes(self) -> None:
        result = self.call_with_flag("1", "execute_code", {"code": "gh issue close 123"})
        self.assertEqual(result["action"], "block")

    def test_allows_github_writes_when_disabled(self) -> None:
        self.assertIsNone(self.call_with_flag("", "terminal", {"command": "gh pr create"}))

    def test_evaluation_error_blocks_only_guarded_tools(self) -> None:
        with (
            patch.dict(os.environ, {guardrails._GITHUB_READONLY_ENV: "1"}),
            patch.object(guardrails, "_command_contains_github_write", side_effect=RuntimeError),
        ):
            result = guardrails._on_pre_tool_call("terminal", {"command": "git status"})
            self.assertEqual(result["action"], "block")
            self.assertIsNone(guardrails._on_pre_tool_call("web_search", {"query": "test"}))


if __name__ == "__main__":
    unittest.main()
