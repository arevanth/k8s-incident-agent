from tools.k8s.describe_node import DESCRIBE_NODE_TOOL, describe_node
from tools.k8s.describe_pod import DESCRIBE_POD_TOOL, describe_pod
from tools.k8s.get_endpoints import GET_ENDPOINTS_TOOL, get_endpoints
from tools.k8s.get_events import GET_EVENTS_TOOL, get_events
from tools.k8s.get_logs import GET_LOGS_TOOL, get_logs
from tools.k8s.get_network_policies import GET_NETWORK_POLICIES_TOOL, get_network_policies
from tools.k8s.get_nodes import GET_NODES_TOOL, get_nodes
from tools.k8s.get_pods import GET_PODS_TOOL, get_pods
from tools.k8s.get_services import GET_SERVICES_TOOL, get_services

TOOLS = [
    GET_PODS_TOOL, GET_EVENTS_TOOL, DESCRIBE_POD_TOOL, GET_LOGS_TOOL,
    GET_SERVICES_TOOL, GET_ENDPOINTS_TOOL, GET_NETWORK_POLICIES_TOOL,
    GET_NODES_TOOL, DESCRIBE_NODE_TOOL,
]
TOOL_FUNCTIONS = {
    "get_pods": get_pods,
    "get_events": get_events,
    "describe_pod": describe_pod,
    "get_logs": get_logs,
    "get_services": get_services,
    "get_endpoints": get_endpoints,
    "get_network_policies": get_network_policies,
    "get_nodes": get_nodes,
    "describe_node": describe_node,
}
