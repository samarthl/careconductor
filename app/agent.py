# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""CareConductor — the orchestrator ("charge nurse").

A doctor's post-visit note is fanned out into downstream actions by specialist
agents, then a coordinator makes sure no follow-up thread is dropped. The root
agent models exactly that hand-off:

    SequentialAgent
      ├─ ParallelAgent (extractors)      ← each writes its orders to session.state
      │    └─ prescription_agent         (output_key="rx")
      └─ followup_agent                  ← reads {rx}, schedules reminders

The extractors are grouped in a `ParallelAgent` so more can be added
independently. The follow-up agent runs *after* the barrier so every order is
already in state when it computes the reminder schedule. State is the only
channel between them: extractors publish via `output_key`, the follow-up agent
consumes via `tool_context.state`.

Everything downstream is mocked (pharmacy e-prescribe, email/SMS) behind MCP
servers and gated on human approval — see the agents for the security design.
No real prescription or message is ever transmitted.
"""

from google.adk.agents import ParallelAgent, SequentialAgent
from google.adk.apps import App

from app.agents.followup import create_followup_agent
from app.agents.prescription import create_rx_agent


def create_root_agent() -> SequentialAgent:
    """Build the orchestrator with fresh sub-agent instances.

    Factory functions return new agents each call, which avoids ADK's "agent
    already has a parent" error if the tree is ever constructed more than once
    (e.g. in tests).
    """
    extractors = ParallelAgent(
        name="order_extractors",
        description="Extracts orders from the note in parallel and writes them to state.",
        sub_agents=[
            create_rx_agent(),
        ],
    )
    return SequentialAgent(
        name="care_conductor",
        description=(
            "Charge-nurse orchestrator: fans a doctor's post-visit note out to "
            "order extractors, then schedules after-visit follow-up reminders."
        ),
        sub_agents=[extractors, create_followup_agent()],
    )


root_agent = create_root_agent()

app = App(
    root_agent=root_agent,
    name="app",
)
