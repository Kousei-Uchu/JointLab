"""Errors a caller of JointLab can catch."""


class AnalysisError(RuntimeError):
    """A solver subprocess failed. The message ends with the real error; `stderr` holds all of it."""

    def __init__(self, stage, returncode, stderr):
        self.stage, self.returncode, self.stderr = stage, returncode, stderr or ''
        lines = self.stderr.strip().splitlines()
        reason = lines[-1] if lines else f'exit code {returncode}'
        super().__init__(f'{stage} failed: {reason}')
