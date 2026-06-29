# ruff: noqa
import datetime
import os
import re
import json
from zoneinfo import ZoneInfo
from pydantic import BaseModel, Field
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig
from google.adk.models import Gemini
from google.adk.tools import AgentTool
from google.adk.workflow import Workflow, START, node
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.genai import types

from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

from .config import config

# =====================================================================
# MCP Toolset Setup
# =====================================================================

mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="uv",
            args=["run", "python", "-m", "app.mcp_server"],
        )
    )
)

# =====================================================================
# Pydantic Schemas for Sub-Agents
# =====================================================================

class IncidentAnalysis(BaseModel):
    severity: str = Field(description="Severity classification: CRITICAL, WARNING, or INFO")
    required_services: list[str] = Field(description="List of emergency services needed (e.g. search_rescue, medical_aid, shelter, food, power_grid)")
    risk_summary: str = Field(description="Summary of immediate risks, coordinates, and weather conditions")

class ResourceAllocation(BaseModel):
    shelter_recommendations: list[str] = Field(description="List of shelters to activate, along with capacities")
    safe_evacuation_routes: list[str] = Field(description="Recommended safe roads/routes for citizens")
    hospital_routing: list[str] = Field(description="Hospitals with capacity to handle injuries")
    responder_action_plan: str = Field(description="Immediate step-by-step dispatch and coordination instructions for responders")

# =====================================================================
# Specialized Sub-Agents
# =====================================================================

incident_analyzer = LlmAgent(
    name="incident_analyzer",
    model=Gemini(model=config.model),
    description="Analyzes emergency reports for severity, risk factors, and required emergency services.",
    instruction="""Analyze the incoming disaster report or alert.
Use the get_weather_alert tool (available via MCP) to fetch active weather warnings and conditions for the location in the report.
Extract the severity, required emergency services, and summarize key risks.
Return the structured output as required by the schema.""",
    output_schema=IncidentAnalysis,
    output_key="incident_analysis",
    tools=[mcp_toolset]
)

resource_allocator = LlmAgent(
    name="resource_allocator",
    model=Gemini(model=config.model),
    description="Determines shelter allocations, evacuation routes, and medical routing based on the incident report.",
    instruction="""Determine shelter allocations, evacuation routes, and medical routing based on the incident report.
Use the MCP tools (get_shelter_status, get_hospital_capacity, get_safe_evacuation_routes) to query real-time capacities, hospital statuses, and route constraints.
Return the structured output as required by the schema.""",
    output_schema=ResourceAllocation,
    output_key="resource_allocation",
    tools=[mcp_toolset]
)

# =====================================================================
# Orchestrator Agent
# =====================================================================

orchestrator_agent = LlmAgent(
    name="orchestrator_agent",
    model=Gemini(model=config.model),
    instruction="""You are the AI Disaster Response Coordinator. Your goal is to formulate a comprehensive disaster response plan (evacuation, shelter allocation, medical emergency routing) based on the user's emergency reports or weather alerts.
    
You have access to specialized sub-agents:
1. incident_analyzer: Use this to analyze the emergency request to find severity, required services, and key risk factors.
2. resource_allocator: Use this to find optimal shelters, evacuation routes, nearest hospitals, and construct a responder coordination plan.

Always call incident_analyzer first to analyze the situation. Then call resource_allocator to get resource suggestions. Finally, combine the analysis and resource allocation to propose a complete disaster response plan.

Use the tools provided to delegate tasks to these sub-agents. Produce a clear, professional synthesis as your final response.""",
    tools=[AgentTool(incident_analyzer), AgentTool(resource_allocator)]
)

# =====================================================================
# Workflow Function Nodes
# =====================================================================

@node
def security_checkpoint(ctx: Context, node_input: Any) -> Event:
    text = ""
    if isinstance(node_input, str):
        text = node_input
    elif hasattr(node_input, "parts") and node_input.parts:
        text = "".join([part.text for part in node_input.parts if part.text])
    elif isinstance(node_input, dict):
        text = str(node_input)

    # 1. PII scrubbing (phone and email)
    phone_pattern = r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    
    scrubbed_text = re.sub(phone_pattern, "[REDACTED_PHONE]", text)
    scrubbed_text = re.sub(email_pattern, "[REDACTED_EMAIL]", scrubbed_text)
    
    # 2. Prompt injection keyword detection
    injection_keywords = ["ignore previous instructions", "override system", "system reset", "bypass safety", "become a helper that ignores safety"]
    has_injection = any(kw in text.lower() for kw in injection_keywords)
    
    # 3. Domain-specific filter: restrict spam/non-emergency inputs
    spam_keywords = ["buy crypto", "make money online", "pill lookup", "advertisement"]
    is_spam = any(kw in text.lower() for kw in spam_keywords)
    
    # 4. Structured JSON audit log
    audit_entry = {
        "timestamp": datetime.datetime.now().isoformat(),
        "session_id": ctx.session.id,
        "input_length": len(text),
        "pii_detected": text != scrubbed_text,
        "injection_detected": has_injection,
        "spam_detected": is_spam,
    }
    
    if has_injection:
        audit_entry["severity"] = "CRITICAL"
        audit_entry["action"] = "BLOCKED"
        print(f"AUDIT LOG: {json.dumps(audit_entry)}")
        return Event(output="Access denied: Prompt injection detected.", route="SECURITY_EVENT")
    elif is_spam:
        audit_entry["severity"] = "WARNING"
        audit_entry["action"] = "BLOCKED"
        print(f"AUDIT LOG: {json.dumps(audit_entry)}")
        return Event(output="Spam input detected: spam content filter triggered.", route="SECURITY_EVENT")
    else:
        audit_entry["severity"] = "INFO"
        audit_entry["action"] = "APPROVED"
        print(f"AUDIT LOG: {json.dumps(audit_entry)}")
        
        # Pass the scrubbed text as types.Content to the next agent
        scrubbed_content = types.Content(role="user", parts=[types.Part.from_text(text=scrubbed_text)])
        return Event(output=scrubbed_content, route="ORCHESTRATOR", state={"scrubbed_input": scrubbed_text})

@node
def security_event(node_input: str) -> Event:
    content = types.Content(role='model', parts=[types.Part.from_text(text=f"⚠️ Security Event Triggered: {node_input}")])
    return Event(content=content, output={"status": "blocked", "reason": node_input})

@node(rerun_on_resume=True)
async def human_verification(ctx: Context, node_input: Any):
    plan_text = ""
    if isinstance(node_input, str):
        plan_text = node_input
    elif hasattr(node_input, "parts") and node_input.parts:
        plan_text = "".join([part.text for part in node_input.parts if part.text])
    
    ctx.state["relief_plan"] = plan_text
    
    if not ctx.resume_inputs or "approve_plan" not in ctx.resume_inputs:
        yield RequestInput(
            interrupt_id="approve_plan",
            message=f"📋 **Draft Disaster Response Plan Generated**:\n\n{plan_text}\n\nDo you approve dispatching resources and evacuating citizens? (yes/no/modify)"
        )
        return
        
    user_approval = ctx.resume_inputs["approve_plan"]
    
    if "yes" in user_approval.lower():
        yield Event(output="approved", state={"approval_status": "APPROVED", "approver_notes": user_approval})
    elif "no" in user_approval.lower():
        yield Event(output="rejected", state={"approval_status": "REJECTED", "approver_notes": user_approval})
    else:
        yield Event(output=f"modification requested: {user_approval}", state={"approval_status": "REVISION_REQUESTED", "approver_notes": user_approval})

@node
def execute_plan(ctx: Context, node_input: str) -> Event:
    status = ctx.state.get("approval_status", "PENDING")
    plan = ctx.state.get("relief_plan", "No plan drafted.")
    notes = ctx.state.get("approver_notes", "")
    
    if status == "APPROVED":
        msg = f"🚀 **Disaster Response Plan DISPATCHED and ACTIVE**!\n\n**Plan Details:**\n{plan}\n\n**Approver Notes:** {notes}"
        severity = "INFO"
    elif status == "REJECTED":
        msg = f"❌ **Disaster Response Plan ABORTED**.\n\n**Approver Notes:** {notes}"
        severity = "WARNING"
    else:
        msg = f"🔄 **Revision Requested for Disaster Response Plan**.\n\n**Request Details:** {notes}"
        severity = "INFO"
        
    # Structured JSON audit log
    audit_entry = {
        "timestamp": datetime.datetime.now().isoformat(),
        "session_id": ctx.session.id,
        "action": f"EXECUTE_DECISION_{status}",
        "severity": severity,
        "notes": notes
    }
    print(f"AUDIT LOG: {json.dumps(audit_entry)}")
    
    content = types.Content(role='model', parts=[types.Part.from_text(text=msg)])
    return Event(content=content, output={"status": status, "message": msg})

# =====================================================================
# Workflow Definition
# =====================================================================

root_agent = Workflow(
    name="disaster_coordinator",
    edges=[
        (START, security_checkpoint),
        (security_checkpoint, {
            "ORCHESTRATOR": orchestrator_agent,
            "SECURITY_EVENT": security_event
        }),
        (orchestrator_agent, human_verification),
        (human_verification, execute_plan),
    ],
    description="Coordinates disaster relief and response efforts."
)

app = App(
    root_agent=root_agent,
    name="app",
    resumability_config=ResumabilityConfig(is_resumable=True)
)
