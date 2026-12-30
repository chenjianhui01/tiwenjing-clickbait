"""Optional real SDK interoperability check. Server runs without site packages."""

import asyncio
import json
import sys
from importlib.metadata import version
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check(path):
    def read(name):
        return json.loads((path / "references" / name).read_text(encoding="utf8"))

    params = StdioServerParameters(
        command=sys.executable,
        env={"TIWENJING_OFFLINE": "1"},
        args=["-B", "-S", str(path / "scripts/mcp_server.py")],
    )
    async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as session:
        init = await session.initialize()
        names = {t.name for t in (await session.list_tools()).tools}
        print(
            "mcp",
            version("mcp"),
            init.serverInfo.name,
            init.serverInfo.version,
            init.protocolVersion,
        )

        async def call(tool, args):
            name = "clickbait_" + tool
            result = await session.call_tool(name, arguments=args)
            if result.isError:
                raise ValueError(result.content)
            parsed = json.loads(result.content[0].text)
            if result.structuredContent != parsed:
                raise ValueError("text and structuredContent differ")
            names.discard(name)
            return parsed

        for topic in ("anchors", "decision", "workflow", "format", "annotation", "start"):
            assert (await call("guide", {"topic": topic}))["text"]
        draft = await call("prepare", {"id": "demo", "title": "会收费吗？"})
        assert draft["neutral"] is None
        invalid = await session.call_tool("clickbait_review", arguments={"record": draft})
        assert invalid.isError
        assert (await call("plan", read("plan.json")))["actionable"] == "standard"
        cues = await call("captions", {"text": "1\n00:00:00,010 --> 00:00:01,100\n有字幕"})
        assert cues["cues"][0]["start_ms"] == 10
        compatible = await call(
            "captions",
            {
                "text": "WEBVTT\n\n00:00.000 --> 00:01.000\n\n00:01.000 --> 00:02.000\n正文",
                "allow_empty_vtt": True,
            },
        )
        assert compatible["empty"][0]["index"] == 1 and compatible["cues"][0]["index"] == 2
        bound = await call("review", {"record": read("binding.json")})
        assert (
            bound["av_checks"]["label"]["state"] == "reachable"
            and bound["D6_by_path"]["demo"]["level"] == 0
        )
        strict = await call(
            "prepare",
            dict(
                id="p",
                title="演示",
                bind=dict(entry="课程", scope="演示", observed_at="2026-01-01T12:00:00Z"),
            ),
        )
        assert strict["binding"]["strict"] and strict["version"] == "0.4"
        for view in ("compact", "audit", "reader", "creator", "summary", "triage"):
            projected = await call("review", dict(record=read("binding.json"), view=view))
            assert (
                projected["D6_by_path"] == {"demo": 0, "extra": 4} and "evidence" not in projected
            )
            assert ("answer" in projected) == (view in ("reader", "creator", "summary"))
            assert ("claims" in projected) == (view == "audit")
        for item in read("examples.json"):
            result = await call("review", {"record": item})
            assert result["id"] == item["id"]
        diff = await call("compare", read("timeline.json"))
        assert not diff["monitor_started"]
        layered = await call("annotate", read("hierarchy.json"))
        assert layered["findings"]["users"]["state"] == "unknown"
        assert len(layered["result"]["evidence"]["claims"]) == 1
        assert (await call("annotate", read("annotation.json")))["result"]["CBI"] == 0
        lean = read("annotation.json")
        del lean["record"]["entry"]
        short = await call("annotate", dict(lean, inherit=True, view="summary"))
        assert short["result"]["label"] and "plan" not in short
        section = await call("guide", dict(topic="workflow", sections=["调度"]))
        assert "actionable" in section["text"] and "## 网页与转刊" not in section["text"]
        assert not names, names
        print("All 7 tools, six guides, all sample records and invalid input OK")


if __name__ == "__main__":
    path = (
        Path(sys.argv[1]).resolve()
        if len(sys.argv) > 1
        else Path(__file__).resolve().parents[1] / "skills/tiwenjing-clickbait"
    )
    asyncio.run(asyncio.wait_for(check(path), 30))
