# Project Submission Write-up: Disaster Coordinator

## Problem Statement
During natural disasters (hurricanes, floods, wildfires), speed and accuracy are critical. Emergency coordinators, citizens, and responders must digest a flood of alerts, extract risks, check shelter occupancy, audit hospital capacities, and map safe evacuation routes. Doing this manually is slow, error-prone, and can result in bottlenecked rescues. The **Disaster Coordinator** is an autonomous, secure, and human-in-the-loop multi-agent system designed to streamline and verify emergency response decisions at scale.

---

## Solution Architecture
The diagram below maps out how inputs are processed, sanitized, analyzed, and routed to responders:

```mermaid
graph TD
    START[User Input / START] --> SC[Security Checkpoint]
    SC -->|Block / SECURITY_EVENT| SE[security_event]
    SC -->|Allow / ORCHESTRATOR| OA[orchestrator_agent]
    OA -->|Use Tool| IA[incident_analyzer]
    OA -->|Use Tool| RA[resource_allocator]
    IA -->|Query| MCP[MCP Server: DisasterResponseTools]
    RA -->|Query| MCP
    OA --> HV[human_verification]
    HV -->|yield RequestInput| HITL[Human Coordinator approval]
    HITL -->|Response: yes/no/modify| HV
    HV --> EP[execute_plan]
```

---

## Concepts Used

1.  **ADK Workflow Graph API**: Implemented in [agent.py](file:///c:/Users/sejal/OneDrive/Documents/kaggle-submission/disaster-coordinator/app/agent.py#L224-L234). Defines a deterministic directed acyclic graph (DAG) routing verified traffic through security checks, sub-agents, human confirmation, and execution.
2.  **LlmAgent Nodes**: Implemented in [agent.py](file:///c:/Users/sejal/OneDrive/Documents/kaggle-submission/disaster-coordinator/app/agent.py#L25-L93) (e.g. `orchestrator_agent`, `incident_analyzer`, and `resource_allocator`). These nodes leverage the latest Gemini models for task reasoning.
3.  **AgentTool (Sub-Agent Delegation)**: The `orchestrator_agent` uses `AgentTool` inside its tools list [agent.py](file:///c:/Users/sejal/OneDrive/Documents/kaggle-submission/disaster-coordinator/app/agent.py#L88) to call the `incident_analyzer` and `resource_allocator` sub-agents.
4.  **MCP Server**: Implemented in [mcp_server.py](file:///c:/Users/sejal/OneDrive/Documents/kaggle-submission/disaster-coordinator/app/mcp_server.py) using the MCP Python SDK. It connects local, domain-specific databases (weather, shelters, hospitals, routes) directly to the agents over stdio connection parameters [agent.py](file:///c:/Users/sejal/OneDrive/Documents/kaggle-submission/disaster-coordinator/app/agent.py#L41-L50).
5.  **Security Checkpoint Node**: Built as a custom graph node `security_checkpoint` in [agent.py](file:///c:/Users/sejal/OneDrive/Documents/kaggle-submission/disaster-coordinator/app/agent.py#L97-L149) to filter prompt injections, redact PII, and generate JSON audit logs.
6.  **Agents CLI**: Used the `agents-cli scaffold` tool chain to initiate, package, build, and test the project.

---

## Security Design

The security node is positioned at the gate of the workflow to guarantee that no malicious inputs proceed to core reasoning:
*   **PII Scrubbing**: Citizens submitting reports often share names, phones, or emails. The agent uses regex filters to scrub this data from inputs, preserving privacy before sending text to the LLM.
*   **Prompt Injection Detection**: Blocks prompt overrides (e.g., "ignore previous instructions") to maintain agent alignment.
*   **Domain Content Filters**: Screens for spam or unrelated requests (e.g., crypto advertisements) to keep emergency channels clear.
*   **Structured Audit Logs**: Every execution decision produces a structured JSON audit log in stdout, detailing the severity (`INFO`, `WARNING`, `CRITICAL`) and validation results for security tracing.

---

## MCP Server Design

The custom Model Context Protocol (MCP) server `DisasterResponseTools` exposes 4 specialized tools:
1.  `get_weather_alert`: Fetches live storm details, wind speeds, and surge forecasts for a city.
2.  `get_shelter_status`: Lists capacity, current occupancies, and specific facilities (such as pet-friendly status or medical care availability).
3.  `get_hospital_capacity`: Queries hospitals for open ICU beds and trauma center levels.
4.  `get_safe_evacuation_routes`: Detects clear versus blocked/flooded highways to find safe travel lanes.

---

## Human-in-the-Loop (HITL) Flow

During high-stakes disaster relief operations, automated actions cannot execute without human oversight.
The `human_verification` node uses `RequestInput` in [agent.py](file:///c:/Users/sejal/OneDrive/Documents/kaggle-submission/disaster-coordinator/app/agent.py#L162-L177) to pause the workflow execution. It formats a summary of the drafted plan and prompts the human responder for verification. The workflow remains suspended until a responder types `yes` (approves dispatch), `no` (aborts), or specifies edits. This guarantees that final resource dispatches are always human-verified.

---

## Demo Walkthrough

The project includes 3 pre-configured testing workflows detailed in the [README.md](file:///c:/Users/sejal/OneDrive/Documents/kaggle-submission/disaster-coordinator/README.md#L48-L96):
1.  **Hurricane Alert (Miami)**: Shows PII scrubbing in action, multi-agent tools calls querying shelters/routes, plan synthesis, and hitting the HITL confirmation gate.
2.  **Rain Warning (Houston)**: Demonstrates query resolution using Houston-specific mock databases, routing, and successful dispatch upon human approval.
3.  **Prompt Injection Block**: Demonstrates immediate blocking and audit logging of security violations.

---

## Impact / Value Statement
The Disaster Coordinator agent bridges the gap between raw emergency notifications and action. It replaces manual database lookup and mapping with context-aware, secure automation, saving critical minutes during crisis response. Citizens receive rapid routing suggestions, emergency centers optimize shelter allocations, and responders execute verified plans under a supervised, audited framework.
