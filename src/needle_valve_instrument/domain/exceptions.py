class InstrumentError(Exception):
    pass


class InvalidSettingsError(InstrumentError):
    def __init__(self, issues):
        super().__init__("; ".join(issue.value for issue in issues))
        self.issues = issues


class LinkError(InstrumentError):
    pass


class FirmwareInstallError(InstrumentError):
    pass
