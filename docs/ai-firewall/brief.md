I want the following task will be done in the MVP cycles.
The code should be written in Python with uv and FastAPI. Log will be written to stdout. 
Ask me everything you need until you will be 100% confident what need to be done

AI FW Engineering Task
Time Expectation and Scope
This task is designed to take 2–3 hours. You are not expected to build a full production
system. Instead, focus on delivering a meaningful and functional prototype.
We recommend spending your time on:
· Designing clear logic for connection evaluation and policy enforcement
· Handling the AI anomaly scoring in a way that reflects real-world constraints
· Making thoughtful architectural decisions and clearly explaining them
Don't get stuck on a boilerplate. Feel free to use in-memory storage, simulated AI scores, or
simplified setups. You’re encouraged to write concise, expressive code and prioritize impactful
areas over polish.
Overview
Your task is to build a backend prototype for an AI-driven firewall. This service will analyze
network connections, apply defined security policies, integrate AI-based anomaly detection, and
determine real-time security actions (allow, alert, block).
Objectives
Your prototype must:
· Provide APIs to:
o Submit network connection data
o Define and manage security policies
· Evaluate connections using:
o Defined security policies
o AI-based anomaly scoring (simulated or external)
· Decide security actions (allow, alert, block) based on combined evaluation results
· Handle scalability and robustness under simulated heavy traffic
Basic Networking Terms
· Destination IP: Target device/server IP for a connection
· Source IP: Initiating device/client IP
· Port: Identifier for network services (HTTP: 80, HTTPS: 443)
· Protocol: Rules for data transmission (TCP, UDP)
API Requirements
POST /connections – Submit connection data
{
"source_ip": "192.168.1.10",
"destination_ip": "10.0.0.5",
"destination_port": 443,
"protocol": "TCP",
"timestamp": "2025-04-30T12:34:56Z"
}
Response (200 OK):
{
"connection_id": "uuid",
"decision": "block",
"anomaly_score": 0.92,
"matched_policy": "P-002"
}
POST /policies – Define security policies
{
"policy_id": "P-002",
"conditions": [
{ "field": "destination_port", "operator": "==", "value": "443" },
{ "field": "source_ip", "operator": "==", "value": "192.168.1.10" }
],
"action": "block"
}
Response (201 Created)
GET /connections/{id} – Retrieve connection decision details
Decision Logic
For every new connection:
1. Obtain anomaly score from AI service.
2. Evaluate connection against policies in insertion order.
3. Apply action of the first matched policy.
4. If no policies match, default to drop.
Anomaly Exception: If anomaly_score > 0.8 and no policy explicitly blocks or alerts, escalate
decision to alert.
AI Anomaly Scoring
Choose one of the following approaches:
· Simulated Scoring (Recommended):
o Implement a simple anomaly scoring function that generates realistic random
scores (0 to 1).
· External AI Integration (Advanced, Optional):
o Integrate with an external AI or public LLM service, documenting and
justifying your choice.
Scalability Considerations
· AI scoring service limit: 100 requests/sec
· System must handle peaks up to 1000 requests/sec
· Bonus: Policy caching, connection persistence, graceful degradation under load
·
Expected Deliverables
To help us understand your thinking and evaluate your approach, please include the following:
· Working Code: A Python-based (or any other preferred programming language)
implementation of the backend service using your preferred framework
· README:
o How to run the code (locally or via script)
o Summary of your design and key decisions
o Description of how you approached anomaly scoring
o Any known limitations or things you'd improve with more time
· Example Requests:
o Sample curl commands or Postman collection for each API endpoint
· Tests:
o Unit or integration tests (even partial) that demonstrate correctness
