from types import SimpleNamespace
from .models import UserInput, OrchestratorResponse
from .classifier import IntentClassifier
from .context import ContextManager
from .invoker import AgentInvoker
from .merger import ResponseMerger

class MasterOrchestratorEngine:
    def __init__(self):
        self.classifier = IntentClassifier()
        self.context_manager = ContextManager()
        self.invoker = AgentInvoker()
        self.merger = ResponseMerger()

    def execute_workflow(self, user_input: UserInput, forced_intents: list = None) -> OrchestratorResponse:
        # Use manual routing if user selected A, B, C, or D[cite: 6]
        if forced_intents:
            manifest = SimpleNamespace(
                intents=forced_intents,
                execution_mode="sequential" if len(forced_intents) > 1 else "single"
            )
            print(f"\n[Manual Routing] Target Agents: {manifest.intents}")
        else:
            # Fallback to automatic routing[cite: 6]
            manifest = self.classifier.classify(user_input.text_content)
        
        scoped_context = self.context_manager.assemble_context(user_input.session_id, manifest.intents)
        
        # Execute the agent(s)[cite: 6]
        agents_output = self.invoker.invoke_agents(
            intents=manifest.intents,
            execution_mode=manifest.execution_mode,
            user_input=user_input,
            context=scoped_context
        )
        
        merged_output = self.merger.merge(agents_output)
        return OrchestratorResponse(
            session_id=user_input.session_id,
            output=merged_output,
            memory_updates=self.context_manager.prepare_memory_updates(agents_output)
        )