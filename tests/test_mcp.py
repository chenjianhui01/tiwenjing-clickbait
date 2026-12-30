import json
import sys
import unittest
from io import BytesIO
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/tiwenjing-clickbait"
sys.path.insert(0, str(SKILL / "scripts"))
from mcp_server import LEGACY, LIMIT, MODERN, PREFIX, TOOLS, respond, serve

META = {PREFIX + "protocolVersion": MODERN, PREFIX + "clientCapabilities": {}}


def request(method, args=None, i=1):
    return dict(jsonrpc="2.0", id=i, method=method, params=args or {})


def modern(method, **params):
    return respond(request(method, dict(params, _meta=META)), None)[0]


class Protocol(unittest.TestCase):
    def test_dual_era(self):
        for revision in LEGACY:
            params = dict(
                protocolVersion=revision,
                capabilities={},
                clientInfo={"name": "test", "version": "1.0"},
            )
            response, rev = respond(request("initialize", params), None)
            self.assertEqual(response["result"]["protocolVersion"], revision)
            self.assertEqual(rev, revision)
            result = respond(request("tools/list"), rev)[0]["result"]
            self.assertEqual(len(result["tools"]), 7)
            self.assertNotIn("resultType", result)
        self.assertEqual(modern("server/discover")["result"]["supportedVersions"][0], MODERN)
        self.assertEqual(modern("tools/list")["result"]["resultType"], "complete")
        self.assertIn("ttlMs", modern("tools/list")["result"])
        self.assertEqual(
            modern("tools/call", name="clickbait_prepare", arguments={"id": "x", "title": "X"})[
                "result"
            ]["structuredContent"]["sources"]["T"]["quote"],
            "X",
        )

    def test_negotiation_and_invalid_messages(self):
        self.assertEqual(respond(request("server/discover"), None)[0]["error"]["code"], -32602)
        params = {"_meta": {**META, PREFIX + "protocolVersion": "2099-12-12"}}
        error = respond(request("tools/list", params), None)[0]["error"]
        self.assertEqual(error["code"], -32022)
        self.assertEqual(error["data"]["requested"], "2099-12-12")
        self.assertEqual(modern("unknown")["error"]["code"], -32601)
        self.assertEqual(modern("tools/call", name="not_an_action")["error"]["code"], -32602)
        self.assertEqual(respond(request("ping", i=True), None)[0]["error"]["code"], -32600)
        self.assertIsNone(
            respond({"jsonrpc": "2.0", "method": "notifications/initialized"}, None)[0]
        )

    def test_guide_sections(self):
        def guide(**args):
            return modern("tools/call", name="clickbait_guide", arguments=args)["result"]

        for topic in ("anchors", "annotation", "decision", "workflow", "format"):
            index = guide(topic=topic, sections=[])["structuredContent"]["sections"]
            full = guide(topic=topic)["structuredContent"]["text"]
            self.assertGreater(len(index), 1)
            self.assertEqual(len(index), full.count("\n## "))
            out = guide(topic=topic, sections=[index[-1], index[0], index[0]])["structuredContent"][
                "text"
            ]
            self.assertEqual(out.count("## " + index[0] + "\n"), 1)
            self.assertTrue(out.startswith("## " + index[0] + "\n"))
            self.assertTrue(out.endswith(full.split("## " + index[-1] + "\n")[-1]))
            self.assertNotIn("\n## " + index[1] + "\n", out)
        for bad in ("调度", ["../"], [None], ["调度", "missing"]):
            self.assertTrue(guide(topic="workflow", sections=bad)["isError"])

    def test_no_arbitrary_paths(self):
        for topic in ("../foo", "/etc/hosts", "anchors.md"):
            self.assertTrue(
                modern("tools/call", name="clickbait_guide", arguments={"topic": topic})["result"][
                    "isError"
                ]
            )
        for topic in ("anchors", "decision", "format", "workflow"):
            self.assertFalse(
                modern("tools/call", name="clickbait_guide", arguments={"topic": topic})["result"][
                    "isError"
                ]
            )
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in TOOLS))

    def test_recover_after_malformed_and_large_messages(self):
        output = BytesIO()
        data = (
            b"not json\n"
            + b"a" * (LIMIT + 40)
            + b"\n"
            + json.dumps(request("ping")).encode()
            + b"\n"
        )
        serve(BytesIO(data), output)
        rows = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual([r["error"]["code"] for r in rows[:2]], [-32700, -32600])
        self.assertEqual(rows[2]["result"], {})
