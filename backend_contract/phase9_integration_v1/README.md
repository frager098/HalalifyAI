# Complete historical HTTP fixture

See the current [AI service handoff](../../docs/phase9/STEP_9_8_10_AI_HANDOFF_V1.md)
for setup, authentication, errors, and evidence limits.

`request.json` is a complete 61-session/50-stock request. `response.json` was
produced through the real HTTP route with fixture-only authentication and source
policy. Neither file contains credentials. The availability timestamp is
illustrative, not original provider delivery evidence. This is development
interface evidence, not live-source approval or a performance test.

`manifest.json` hashes canonical UTF-8/LF sample contents. Prediction rows
reproduce on replay; response UUID and generation timestamp change.
