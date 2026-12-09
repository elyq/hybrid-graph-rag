# Node: Pr2Manager.pick_up
# ID: Pr2Manager.pick_up_16ad5f57
# Score: 0.7575490830703755
# Source: framework

    def pick_up(self):
        if ProcessModuleManager.execution_type == "simulated":
            return Pr2PickUp(self._pick_up_lock)