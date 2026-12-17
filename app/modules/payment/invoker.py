from .commands.base import PaymentCommand, PaymentContext


class PaymentCommandInvoker:
    def __init__(self, audit_repo=None):
        self.audit_repo = audit_repo

    def run(self, command: PaymentCommand) -> PaymentContext:
        try:
            result = command.execute()
            if self.audit_repo is not None:
                self.audit_repo.log(result.payment_ref, f"COMMAND_FINISHED:{result.status}")
            return result
        except (ValueError, RuntimeError, TimeoutError, ConnectionError) as exc:
            command.ctx.failure_reason = str(exc)
            compensated = command.compensate()
            if self.audit_repo is not None:
                self.audit_repo.log(compensated.payment_ref, f"COMMAND_COMPENSATED:{compensated.failure_reason}")
            return compensated
