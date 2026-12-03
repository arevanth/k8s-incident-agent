from tools.k8s.describe_pod import DESCRIBE_POD_TOOL, describe_pod
from tools.k8s.get_events import GET_EVENTS_TOOL, get_events
from tools.k8s.get_pods import GET_PODS_TOOL, get_pods

TOOLS = [GET_PODS_TOOL, GET_EVENTS_TOOL, DESCRIBE_POD_TOOL]
TOOL_FUNCTIONS = {"get_pods": get_pods, "get_events": get_events, "describe_pod": describe_pod}
