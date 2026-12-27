"""Session-only OAuth grants. Refresh runs on the provider worker."""
import time
import threading


class Grant:
    def __init__(self, data, renew):
        self.lock = threading.Lock()
        self.renew = renew
        self.refresh = None
        self.update(data)

    def update(self, data):
        self.access = data["access_token"]
        self.refresh = data.get("refresh_token") or self.refresh
        self.expiry = time.monotonic() + int(data.get("expires_in", 3600))

    def current(self):
        with self.lock:
            if time.monotonic() + 30 >= self.expiry:
                if not self.refresh:
                    raise RuntimeError("Session expired. Reconnect in Settings.")
                try:
                    self.update(self.renew(self.refresh))
                except Exception:
                    self.refresh = self.access = None
                    raise RuntimeError("Session refresh failed. Reconnect in Settings.") from None
            if not self.access:
                raise RuntimeError("Session unavailable. Reconnect in Settings.")
            return self.access


class GoogleHeaders(dict):
    def __init__(self, data, config, post):
        def renew(value):
            body = dict(client_id=config["client_id"], client_secret=config["client_secret"],
                        grant_type="refresh_token", refresh_token=value)
            return post("oauth2.googleapis.com", "/token", body, "Google refresh", form=True)[0]
        self.grant = Grant(data, renew)
        super().__init__({"x-goog-user-project": config["project_id"],
                          "Authorization": "Bearer " + data["access_token"]})

    def current(self):
        self["Authorization"] = "Bearer " + self.grant.current()
        return dict(self)
