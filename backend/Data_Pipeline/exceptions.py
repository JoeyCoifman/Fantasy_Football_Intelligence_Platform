"""Custom exceptions for data pipeline loaders."""


class DatasetNotAvailableYetError(Exception):
    """The requested current-season dataset has not been published yet."""
