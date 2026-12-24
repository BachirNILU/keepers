# 3. Local-first models through one OpenAI-compatible client

**Context.** Photographers' work is private and often under contract. Cloud vision models cost
per image and send pixels off the machine.

**Decision.** All model calls use the OpenAI-compatible chat API. The suggested setup is Ollama on
the same machine; any compatible server works by changing a URL. AI features are optional and
everything else works with models off. Only pixels are sent, re-encoded without metadata. Usage
(calls, tokens, seconds) is recorded per task and model.

**Consequences.** No vendor lock-in and no data leaves the machine by default. Local models are
slower and weaker than the best cloud ones, so outputs are validated against a schema, retried,
guarded, and approved by a person.
