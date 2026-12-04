"""Every tool: its definition (what Claude sees) paired with its function (what our code runs)."""
from dataclasses import dataclass
from typing import Callable

from tools.k8s.describe_node import DESCRIBE_NODE_TOOL, describe_node
from tools.k8s.describe_pod import DESCRIBE_POD_TOOL, describe_pod
from tools.k8s.get_endpoints import GET_ENDPOINTS_TOOL, get_endpoints
from tools.k8s.get_events import GET_EVENTS_TOOL, get_events
from tools.k8s.get_logs import GET_LOGS_TOOL, get_logs
from tools.k8s.get_network_policies import GET_NETWORK_POLICIES_TOOL, get_network_policies
from tools.k8s.get_nodes import GET_NODES_TOOL, get_nodes
from tools.k8s.get_pods import GET_PODS_TOOL, get_pods
from tools.k8s.get_services import GET_SERVICES_TOOL, get_services


@dataclass(frozen=True)
class Tool:
    definition: dict      # sent to Claude: name, description, input_schema
    function: Callable    # run by our code when Claude asks for this tool

    @property
    def name(self) -> str:
        return self.definition["name"]


GET_PODS = Tool(definition=GET_PODS_TOOL, function=get_pods)
GET_EVENTS = Tool(definition=GET_EVENTS_TOOL, function=get_events)
DESCRIBE_POD = Tool(definition=DESCRIBE_POD_TOOL, function=describe_pod)
GET_LOGS = Tool(definition=GET_LOGS_TOOL, function=get_logs)
GET_SERVICES = Tool(definition=GET_SERVICES_TOOL, function=get_services)
GET_ENDPOINTS = Tool(definition=GET_ENDPOINTS_TOOL, function=get_endpoints)
GET_NETWORK_POLICIES = Tool(definition=GET_NETWORK_POLICIES_TOOL, function=get_network_policies)
GET_NODES = Tool(definition=GET_NODES_TOOL, function=get_nodes)
DESCRIBE_NODE = Tool(definition=DESCRIBE_NODE_TOOL, function=describe_node)

ALL_TOOLS = (GET_PODS, GET_EVENTS, DESCRIBE_POD, GET_LOGS, GET_SERVICES, GET_ENDPOINTS,
             GET_NETWORK_POLICIES, GET_NODES, DESCRIBE_NODE)
