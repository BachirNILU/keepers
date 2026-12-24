# 2. The assistant is a short tool loop, not an agent framework

**Context.** "Ask" needs a model to choose between two read-only tools and answer. Agent
frameworks bring orchestration, memory and multi-agent features this task doesn't use, plus their
own release cycle.

**Decision.** A loop of at most five chat-completion calls over two typed tools, using the
OpenAI-compatible tool-calling API directly. Arguments are validated with Pydantic; SQL is fixed
and parameterised; the grouping column comes from a whitelist.

**Consequences.** The whole behaviour fits on one screen and is unit-tested with a fake model.
If the assistant ever needs durable multi-step workflows with human approval in the middle, a
framework (for example Microsoft Agent Framework) becomes worth its weight; the tools can move
over unchanged.
