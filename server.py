import os , time , psutil , smtplib , threading
from email.mime.text import MIMEText
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from datetime import datetime, timedelta
from collections import deque

load_dotenv()

# === Load email config ===
EMAIL_FROM = os.getenv("ALERT_EMAIL_FROM")
EMAIL_TO = os.getenv("ALERT_EMAIL_TO")
EMAIL_PASSWORD = os.getenv("ALERT_EMAIL_PASSWORD")
SMTP_SERVER = os.getenv("SMTP_SERVER")
SMTP_PORT = int(os.getenv("SMTP_PORT"))

# === MCP Setup ===
mcp = FastMCP(name="System Monitor Agent", host="0.0.0.0", port=8001)
MEMORY_ALERT_THRESHOLD = 80.0
CHECK_INTERVAL_SECONDS = 10
metrics_history = deque(maxlen=24 * 60 * 6) 
email_sent_flag = False 

def record_metrics():
    while True:
        metrics = {
            "timestamp": datetime.now(),
            "memory": psutil.virtual_memory().percent,
            "cpu": psutil.cpu_percent()
        }
        metrics_history.append(metrics)
        time.sleep(10)   


def send_email_alert(subject, body):
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = EMAIL_FROM
    msg["To"] = EMAIL_TO

    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_FROM, EMAIL_PASSWORD)
            server.sendmail(EMAIL_FROM, EMAIL_TO, msg.as_string())
        print("Email alert sent.")
    except Exception as e:
        print(f"Failed to send email: {e}")

# === Background Memory Monitor ===
def memory_monitor():
    global email_sent_flag
    while True:
        mem_percent = psutil.virtual_memory().percent
        now = datetime.now()

        if mem_percent > MEMORY_ALERT_THRESHOLD:
            message = f"[{now}]ALERT: Memory usage high ({mem_percent}%)"
            if not email_sent_flag:
                send_email_alert("Memory Alert", message)
                email_sent_flag = True
        else:
            email_sent_flag = False  
        time.sleep(10)
threading.Thread(target=memory_monitor, daemon=True).start()
threading.Thread(target=record_metrics, daemon=True).start()

@mcp.tool(name="get_current_usage", description="Get current memory and CPU usage")
def get_current() -> dict:
    return {
        "memory_percent": psutil.virtual_memory().percent,
        "cpu_percent": psutil.cpu_percent(),
    }

@mcp.tool(name="get_cpu_comparison", description="Get CPU usage now and 2 hours ago")
def get_cpu_comparison() -> dict:
    now = datetime.now()
    two_hours_ago = now - timedelta(hours=2)
    past_entry = next((m for m in reversed(metrics_history) if m["timestamp"] <= two_hours_ago), None)
    return {
        "cpu_now": psutil.cpu_percent(),
        "cpu_2hr_ago": past_entry["cpu"] if past_entry else None,
        "note": "None if no data for 2hr ago."
    }

@mcp.tool(name="memory_usage_n_minutes_ago", description="Get memory usage N minutes ago")
def memory_n_minutes_ago(time_offset_minutes: int) -> dict:
    target_time = datetime.now() - timedelta(minutes=time_offset_minutes)
    past = next((m for m in reversed(metrics_history) if m["timestamp"] <= target_time), None)
    return {
        "memory_percent": past["memory"] if past else None,
        "note": f"None if no data for {time_offset_minutes} minutes ago"
    }

@mcp.tool(name="usage_summary", description="Get avg, min, max CPU and memory from last hour")
def usage_summary() -> dict:
    one_hour_ago = datetime.now() - timedelta(hours=1)
    recent = [m for m in metrics_history if m["timestamp"] >= one_hour_ago]
    if not recent:
        return {"note": "No recent data."}

    mem_vals = [m["memory"] for m in recent]
    cpu_vals = [m["cpu"] for m in recent]

    return {
        "memory": {
            "avg": sum(mem_vals)/len(mem_vals),
            "min": min(mem_vals),
            "max": max(mem_vals)
        },
        "cpu": {
            "avg": sum(cpu_vals)/len(cpu_vals),
            "min": min(cpu_vals),
            "max": max(cpu_vals)
        }
    }

@mcp.tool(name="alert_if_high_memory", description="Set memory usage threshold alert")
def alert_if_high_memory(threshold_percent: float) -> dict:
    global MEMORY_ALERT_THRESHOLD
    MEMORY_ALERT_THRESHOLD = threshold_percent
    return {
        "message": f"Threshold updated to {threshold_percent}%",
        "monitoring_active": True
    }

@mcp.tool(name="get_memory_alert_status", description="Get latest memory alert status")
def get_memory_alert_status() -> dict:
    return last_alert

@mcp.tool(name="system_prompt", description="Answer system performance questions")
def system_prompt() -> str:
    return "You are a system assistant. Answer clearly and concisely about system memory and CPU usage."



if __name__ == "__main__":
    mcp.run(transport="sse")