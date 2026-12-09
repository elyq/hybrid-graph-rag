# Node: DonbotManager.pick_up
# ID: DonbotManager.pick_up_3218db3f
# Score: 0.7295069965579886
# Source: framework

    def pick_up(self):
        if ProcessModuleManager.execution_type == "simulated":
            return DonbotPickUp(self._pick_up_lock)