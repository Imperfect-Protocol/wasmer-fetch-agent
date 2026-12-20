"""Minimal WASIX gRPC stub.

gRPC transport is unavailable in this WASIX build; creating a channel
succeeds, but any RPC raises RpcError so uagents' Almanac version probe
fails fast (contract interactions are disabled, mailbox chat works).
"""


class RpcError(Exception):
    pass


class Channel:
    pass


class StatusCode:
    OK = 0
    UNIMPLEMENTED = 12


class _DummyChannel(Channel):
    def unary_unary(self, *args, **kwargs):
        def call(*_args, **_kwargs):
            raise RpcError("grpc unavailable in wasix build")
        return call

    def unary_stream(self, *args, **kwargs):
        return self.unary_unary(*args, **kwargs)

    def stream_unary(self, *args, **kwargs):
        return self.unary_unary(*args, **kwargs)

    def stream_stream(self, *args, **kwargs):
        return self.unary_unary(*args, **kwargs)

    def subscribe(self, *args, **kwargs):
        return None

    def unsubscribe(self, *args, **kwargs):
        return None

    def close(self):
        pass


def ssl_channel_credentials(*args, **kwargs):
    return object()


def secure_channel(*args, **kwargs):
    return _DummyChannel()


def insecure_channel(*args, **kwargs):
    return _DummyChannel()


def unary_unary_rpc_method_handler(*args, **kwargs):
    return object()


def method_handlers_generic_handler(*args, **kwargs):
    return object()


class _Experimental:
    @staticmethod
    def unary_unary(*args, **kwargs):
        def call(*_args, **_kwargs):
            raise RpcError("grpc unavailable in wasix build")
        return call

    unary_stream = unary_unary
    stream_unary = unary_unary
    stream_stream = unary_unary


experimental = _Experimental()


def __getattr__(name):
    def _unavailable(*args, **kwargs):
        return None
    return _unavailable
