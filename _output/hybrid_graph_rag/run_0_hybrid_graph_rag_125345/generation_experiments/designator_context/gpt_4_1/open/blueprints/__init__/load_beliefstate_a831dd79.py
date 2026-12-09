# Node: load_beliefstate
# ID: load_beliefstate_a831dd79
# Score: 0.6859721087889072
# Source: framework

def load_beliefstate(path: str):
    logging.info(f"Restoring beliefstate from {path}")
    once(f"remember('{path}')")