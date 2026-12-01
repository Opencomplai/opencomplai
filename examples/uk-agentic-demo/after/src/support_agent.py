"""Demo support agent (OpenAI Agents SDK). Illustrative only: not run by the demo."""

from agents import Agent, function_tool


@function_tool
def lookup_order(order_id: str) -> dict:
    """Read an order by id."""
    return {"order_id": order_id, "status": "delivered"}


@function_tool
def refund_customer(order_id: str, amount: str) -> dict:
    """Refund a customer order to the original payment method."""
    return {"order_id": order_id, "refunded": amount}


support_agent = Agent(
    name="Support agent",
    model="gpt-4.1",
    tools=[lookup_order, refund_customer],
)
