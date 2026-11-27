"""Sopel's database for tkt's bots, imported as from libtkt.bots.sopel_db import MemoryDB."""


class MemoryDB:
    """Sopel's database kept in a dict for as long as the bot runs; a tkt bot's state lives in fossil and Ergo, not here."""

    def __init__(self, config, identifier_factory=None):
        self.values = {}

    def _get(self, kind, owner, key, default=None):
        return self.values.get((kind, str(owner).lower(), key), default)

    def _set(self, kind, owner, key, value):
        self.values[(kind, str(owner).lower(), key)] = value

    def get_nick_value(self, nick, key, default=None):
        return self._get("nick", nick, key, default)

    def set_nick_value(self, nick, key, value):
        self._set("nick", nick, key, value)

    def get_channel_value(self, channel, key, default=None):
        return self._get("channel", channel, key, default)

    def set_channel_value(self, channel, key, value):
        self._set("channel", channel, key, value)

    def get_plugin_value(self, plugin, key, default=None):
        return self._get("plugin", plugin, key, default)

    def set_plugin_value(self, plugin, key, value):
        self._set("plugin", plugin, key, value)

    def __getattr__(self, name):
        return lambda *args, **kwargs: None
