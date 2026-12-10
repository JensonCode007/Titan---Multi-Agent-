from prometheus_client import start_http_server, Counter, Histogram
#Prometheus Observability Begins here boss

agent_requests_total = Counter(
    "agent_requests_total",   #Name of the counter
    "Total requests handled, labeled by which agent handled them", #Help(in terms of prometheus)/desc of the counter(what it does)
    ["agent"] #Label of the counter
)
planner_routing_failures_total = Counter(
    "planner_routing_failures_total",
    "Total failuers of the planner, failed to route to a specific agent regarding to the prompt",
)
agent_response_seconds = Histogram(
    "agent_response_seconds",
    "Time taken by an agent to respond according to the user prompt",
    ["agent"]
)
relevant_memory_search_found = Counter(
    "relevant_memory_search_found",
    "Counts the hits/misses based on if a relevant memory is retrieved",
    ["found"]
)
token_usage = Histogram(
    "token_usage",
    "Tracks the tokens used/usage, labled by call_type",
    ["call_type"]
)

def start_metrics_server(port):
    start_http_server(port, addr="127.0.0.1")
