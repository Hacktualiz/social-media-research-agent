import asyncio
from smra.models import MissionBrief, Platform
from smra.orchestrator import ResearchOrchestrator

async def main():
    orch = ResearchOrchestrator(provider="mock")
    brief = MissionBrief(
        subject="vibe coding",
        objective="Identifier tendances, créateurs et préoccupations.",
        platforms=[Platform.LINKEDIN, Platform.TIKTOK, Platform.YOUTUBE, Platform.REDDIT, Platform.X, Platform.FACEBOOK],
        period_days=30,
    )
    mission = orch.new_mission(brief)
    result = await orch.execute(mission, workspace="research_missions", event_callback=lambda s, m: print(f"  [{s}] {m}"))
    print("\nSTATUS:", result.final_status.value)
    print("SUMMARY:", result.status_summary)
    print("RETAINED:", len(result.records), "EVIDENCE:", len(result.evidence), "CLAIMS:", len(result.claims))
    print("DELIVERABLES:", result.deliverables)

asyncio.run(main())
