"""Interactive mode support for agent orchestrator."""

import sys
from typing import Optional, List
from enum import Enum
from loguru import logger

from figma_to_blazor_agent.generation.generator import GeneratedCode
from figma_to_blazor_agent.mapping.models import ComponentMapping


class UserDecision(str, Enum):
    """User decisions in interactive mode."""
    APPROVE = "approve"
    REJECT = "reject"
    MODIFY = "modify"
    SKIP = "skip"
    APPROVE_ALL = "approve_all"
    REJECT_ALL = "reject_all"


class InteractiveSession:
    """Manages interactive user prompts and feedback collection."""
    
    def __init__(self, auto_approve: bool = False):
        """
        Initialize interactive session.
        
        Args:
            auto_approve: If True, automatically approve all changes
        """
        self.auto_approve = auto_approve
        self.approval_history: List[tuple[str, UserDecision]] = []
        self.feedback_history: List[tuple[str, str]] = []
        self._approve_all = False
        self._reject_all = False
        
        logger.info(f"InteractiveSession initialized (auto_approve={auto_approve})")
    
    async def review_generated_code(
        self,
        generated_code: GeneratedCode,
        mapping: ComponentMapping
    ) -> tuple[UserDecision, Optional[str]]:
        """
        Prompt user to review generated code.
        
        Args:
            generated_code: Generated code to review
            mapping: Component mapping used for generation
            
        Returns:
            Tuple of (user decision, optional feedback)
        """
        component_name = generated_code.component_name
        
        # Check for auto-approve or previous approve/reject all
        if self.auto_approve or self._approve_all:
            logger.info(f"Auto-approving {component_name}")
            decision = UserDecision.APPROVE
            self.approval_history.append((component_name, decision))
            return decision, None
        
        if self._reject_all:
            logger.info(f"Auto-rejecting {component_name}")
            decision = UserDecision.REJECT
            self.approval_history.append((component_name, decision))
            return decision, None
        
        # Display component information
        self._display_component_info(generated_code, mapping)
        
        # Display generated code preview
        self._display_code_preview(generated_code)
        
        # Prompt for decision
        decision, feedback = await self._prompt_for_decision(component_name)
        
        # Handle approve/reject all
        if decision == UserDecision.APPROVE_ALL:
            self._approve_all = True
            decision = UserDecision.APPROVE
        elif decision == UserDecision.REJECT_ALL:
            self._reject_all = True
            decision = UserDecision.REJECT
        
        # Record decision
        self.approval_history.append((component_name, decision))
        if feedback:
            self.feedback_history.append((component_name, feedback))
        
        return decision, feedback
    
    async def request_regeneration_feedback(
        self,
        component_name: str,
        previous_attempt: GeneratedCode
    ) -> Optional[str]:
        """
        Request feedback for regenerating a component.
        
        Args:
            component_name: Name of component to regenerate
            previous_attempt: Previous generation attempt
            
        Returns:
            User feedback for regeneration or None if skipped
        """
        print("\n" + "=" * 60)
        print(f"REGENERATION REQUEST: {component_name}")
        print("=" * 60)
        print("\nThe previous generation was rejected.")
        print("Please provide feedback to improve the next generation:")
        print("(Press Enter with no input to skip regeneration)\n")
        
        feedback = input("Feedback: ").strip()
        
        if not feedback:
            logger.info(f"User skipped regeneration for {component_name}")
            return None
        
        logger.info(f"User provided regeneration feedback for {component_name}")
        self.feedback_history.append((component_name, f"Regeneration: {feedback}"))
        
        return feedback
    
    async def confirm_batch_operation(
        self,
        operation: str,
        component_count: int
    ) -> bool:
        """
        Confirm a batch operation before proceeding.
        
        Args:
            operation: Description of operation
            component_count: Number of components affected
            
        Returns:
            True if user confirms, False otherwise
        """
        if self.auto_approve:
            return True
        
        print("\n" + "=" * 60)
        print(f"CONFIRM BATCH OPERATION")
        print("=" * 60)
        print(f"\nOperation: {operation}")
        print(f"Components: {component_count}")
        print("\nDo you want to proceed? (y/n): ", end="")
        
        response = input().strip().lower()
        confirmed = response in ['y', 'yes']
        
        logger.info(f"Batch operation {'confirmed' if confirmed else 'cancelled'} by user")
        
        return confirmed
    
    def _display_component_info(
        self,
        generated_code: GeneratedCode,
        mapping: ComponentMapping
    ) -> None:
        """Display component information."""
        print("\n" + "=" * 60)
        print(f"COMPONENT REVIEW: {generated_code.component_name}")
        print("=" * 60)
        print(f"\nFigma Component: {mapping.source_component.name}")
        print(f"Blazor Component: {mapping.target_blazor_component}")
        print(f"MudBlazor Base: {mapping.mud_blazor_base}")
        print(f"Generation Mode: {generated_code.mode.value}")
        
        if generated_code.llm_metadata:
            tokens = generated_code.llm_metadata.get("tokens_used", 0)
            model = generated_code.llm_metadata.get("model", "unknown")
            print(f"LLM Model: {model}")
            print(f"Tokens Used: {tokens}")
        
        if mapping.unmapped_properties:
            print(f"\nUnmapped Properties: {len(mapping.unmapped_properties)}")
            for prop in mapping.unmapped_properties[:3]:
                print(f"  - {prop}")
            if len(mapping.unmapped_properties) > 3:
                print(f"  ... and {len(mapping.unmapped_properties) - 3} more")
        
        if generated_code.parsing_errors:
            print(f"\nParsing Errors: {len(generated_code.parsing_errors)}")
            for error in generated_code.parsing_errors:
                print(f"  - {error}")
        
        if generated_code.generation_errors:
            print(f"\nGeneration Errors: {len(generated_code.generation_errors)}")
            for error in generated_code.generation_errors:
                print(f"  - {error}")
    
    def _display_code_preview(self, generated_code: GeneratedCode) -> None:
        """Display a preview of generated code."""
        print("\n" + "-" * 60)
        print("CODE PREVIEW")
        print("-" * 60)
        
        if generated_code.razor_code:
            lines = generated_code.razor_code.split('\n')
            preview_lines = min(20, len(lines))
            print(f"\nRazor Code (first {preview_lines} lines):")
            print("-" * 40)
            for line in lines[:preview_lines]:
                print(line)
            if len(lines) > preview_lines:
                print(f"... ({len(lines) - preview_lines} more lines)")
        
        if generated_code.stylesheet:
            lines = generated_code.stylesheet.split('\n')
            preview_lines = min(10, len(lines))
            print(f"\nStylesheet (first {preview_lines} lines):")
            print("-" * 40)
            for line in lines[:preview_lines]:
                print(line)
            if len(lines) > preview_lines:
                print(f"... ({len(lines) - preview_lines} more lines)")
        
        print("-" * 60)
    
    async def _prompt_for_decision(
        self,
        component_name: str
    ) -> tuple[UserDecision, Optional[str]]:
        """
        Prompt user for a decision on generated code.
        
        Args:
            component_name: Name of component being reviewed
            
        Returns:
            Tuple of (decision, optional feedback)
        """
        print("\nOptions:")
        print("  [a] Approve - Accept and write this component")
        print("  [r] Reject - Reject and skip this component")
        print("  [m] Modify - Reject and provide feedback for regeneration")
        print("  [s] Skip - Skip this component for now")
        print("  [A] Approve All - Approve this and all remaining components")
        print("  [R] Reject All - Reject this and all remaining components")
        print("\nYour decision (a/r/m/s/A/R): ", end="")
        
        response = input().strip().lower()
        
        decision_map = {
            'a': UserDecision.APPROVE,
            'r': UserDecision.REJECT,
            'm': UserDecision.MODIFY,
            's': UserDecision.SKIP,
        }
        
        # Handle uppercase for approve/reject all
        if response == 'a' and response.isupper():
            return UserDecision.APPROVE_ALL, None
        if response == 'r' and response.isupper():
            return UserDecision.REJECT_ALL, None
        
        decision = decision_map.get(response, UserDecision.SKIP)
        
        # If modify, request feedback
        feedback = None
        if decision == UserDecision.MODIFY:
            print("\nPlease provide feedback for regeneration:")
            feedback = input("Feedback: ").strip()
            if not feedback:
                print("No feedback provided, treating as reject.")
                decision = UserDecision.REJECT
        
        logger.info(f"User decision for {component_name}: {decision.value}")
        
        return decision, feedback
    
    def get_approval_summary(self) -> dict:
        """
        Get summary of approval decisions.
        
        Returns:
            Dictionary with approval statistics
        """
        total = len(self.approval_history)
        approved = sum(1 for _, d in self.approval_history if d == UserDecision.APPROVE)
        rejected = sum(1 for _, d in self.approval_history if d == UserDecision.REJECT)
        modified = sum(1 for _, d in self.approval_history if d == UserDecision.MODIFY)
        skipped = sum(1 for _, d in self.approval_history if d == UserDecision.SKIP)
        
        return {
            "total_reviewed": total,
            "approved": approved,
            "rejected": rejected,
            "modified": modified,
            "skipped": skipped,
            "approval_rate": (approved / total * 100) if total > 0 else 0
        }
    
    def get_feedback_summary(self) -> List[tuple[str, str]]:
        """
        Get all collected feedback.
        
        Returns:
            List of (component_name, feedback) tuples
        """
        return self.feedback_history.copy()
