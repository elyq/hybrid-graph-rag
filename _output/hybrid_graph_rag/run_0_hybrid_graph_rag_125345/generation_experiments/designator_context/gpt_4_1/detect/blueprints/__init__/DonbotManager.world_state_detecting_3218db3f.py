# Node: DonbotManager.world_state_detecting
# ID: DonbotManager.world_state_detecting_3218db3f
# Score: 0.7929408207719426
# Source: framework

    def world_state_detecting(self):
        if ProcessModuleManager.execution_type == "simulated":
            return DonbotWorldStateDetecting(self._world_state_detecting_lock)