"""Run the pinned PropFlow routing component on synthetic inquiries in isolation."""

import json
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]) / "services" / "ai-qualification"))
    from app.automation import decide_route

    routes = []
    for item in json.load(sys.stdin)["deliveries"]:
        route, _ = decide_route(item["qualification"], {}, item["match"], item["email"])
        routes.append(route)
    print(json.dumps({"routes": routes}))
