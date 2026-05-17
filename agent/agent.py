"""
agent.py — Core agent using LangChain LCEL.

Tool calling is done safely: if Groq fails to parse tools,
we fall back to a no-tools call so the conversation still works.
"""
import os
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import AIMessage, ToolMessage, HumanMessage
from agent.prompts import build_system_prompt
from agent.memory import get_history, add_exchange
from tools.bigcommerce import set_store_context
from tools.registry import get_tools_for_store


def build_agent(store_config: dict, session_id: str) -> "AgentWithMemory":
    # 1. Inject store credentials
    set_store_context(store_config)

    # 2. Groq LLM
    llm = ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=0,
        api_key=os.getenv("GROQ_API_KEY"),
        max_tokens=1024,
    )

    # 3. Tools
    tools = get_tools_for_store(store_config)
    tools_by_name = {t.name: t for t in tools}

    # 4. Prompt Construction with UI Identity Rules
    base_system_prompt = build_system_prompt(store_config)
    
    # Injecting the strict UI formatting and logic gates here
    # Injecting the strict UI formatting and logic gates here
    identity_rules = """
    🚨 **CRITICAL INSTRUCTION FOR ORDERS & SECURITY:** 🚨
    If the user asks about an order, tracking, or history, you MUST verify their identity first.

    RULE 1: If you do not know the user's email, you MUST output EXACTLY [FORM:IDENTITY] and nothing else.
    RULE 2: Once the user provides their Name and Email, use the `send_verification_otp` tool.
    RULE 3: When they reply with the code, use the `verify_otp` tool. 
    
    RULE 4: ONLY IF verification is "Success", you MUST immediately call the `list_customer_orders` tool. Do NOT claim that orders are listed until you have actually successfully executed the tool and received the real data back.

    🚨 **INTERACTIVE FOLLOW-UPS:** 🚨
    At the end of EVERY response, you MUST provide 2 or 3 short follow-up questions the user might want to ask. Wrap each question in double square brackets. 
    Example format:
    [[Track shipment]] [[Cancel this order]] [[Return policy]]
    """

    # Combine the base prompt with our new rules
    full_system_prompt = base_system_prompt + "\n\n" + identity_rules

    prompt = ChatPromptTemplate.from_messages([
        ("system", full_system_prompt),
        MessagesPlaceholder("chat_history"),
        MessagesPlaceholder("messages"),
    ])

    # 5. Two chains: one with tools bound, one without (fallback)
    llm_with_tools = llm.bind_tools(tools, tool_choice="auto") if tools else llm
    chain          = prompt | llm_with_tools
    chain_no_tools = prompt | llm

    return AgentWithMemory(chain, chain_no_tools, tools_by_name, session_id)


class AgentWithMemory:
    """
    Manual tool-calling loop with fallback.
    If Groq rejects the tool call format, retries without tools.
    """
    MAX_ITERATIONS = 5

    def __init__(self, chain, chain_no_tools, tools_by_name: dict, session_id: str):
        self.chain          = chain
        self.chain_no_tools = chain_no_tools
        self.tools_by_name  = tools_by_name
        self.session_id     = session_id

    def _build_inputs(self, messages):
        return {
            "chat_history": get_history(self.session_id),
            "messages":     messages,
        }

    def invoke(self, input_dict: dict) -> dict:
        user_message = input_dict["input"]
        messages     = [HumanMessage(content=user_message)]
        response     = None

        for i in range(self.MAX_ITERATIONS):
            try:
                response = self.chain.invoke(self._build_inputs(messages))
            except Exception as tool_err:
                # Groq rejected the tool schema — fall back to plain LLM
                print(f"[Tool call failed, falling back to no-tools]: {tool_err}")
                response = self.chain_no_tools.invoke(self._build_inputs(messages))
                break

            messages.append(response)

            # No tool calls -> final answer
            tool_calls = getattr(response, "tool_calls", None)
            if not tool_calls:
                break

            # Execute tools
            for tool_call in tool_calls:
                tool = self.tools_by_name.get(tool_call["name"])
                if tool is None:
                    result = f"Error: unknown tool '{tool_call['name']}'."
                else:
                    try:
                        result = tool.invoke(tool_call["args"])
                    except Exception as e:
                        result = f"Tool error: {e}"

                messages.append(ToolMessage(
                    content=str(result),
                    tool_call_id=tool_call["id"],
                ))

        output = response.content if response and hasattr(response, "content") else "Sorry, I could not process that."
        add_exchange(self.session_id, user_message, output)
        return {"output": output}