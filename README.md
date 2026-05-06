# AI Agent for Auto Service

AI-powered request handler for auto service businesses. Classifies requests, collects vehicle data, calculates costs.

## Live Demo
🔗 **https://ai-autoservice.demo.autopilot-smm.info**

## Features
- Request classification (diagnostics, repair, maintenance, tire service)
- Vehicle data extraction from text (brand, model, VIN)
- Cost calculation based on service type and vehicle
- Multi-step workflow: classify → collect data → calculate → respond
- Manager approval simulation

## Tech Stack
- Python, FastAPI, Jinja2
- Tailwind CSS + DaisyUI
- htmx for dynamic UI updates
- Tabler Icons

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Built by **DevRoy** — AI Dev Team
