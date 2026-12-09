# Node: BoxyManager.world_state_detecting
# ID: BoxyManager.world_state_detecting_e631e9a8
# Score: 0.7240428475799556
# Source: framework

    def world_state_detecting(self):
        if ProcessModuleManager.execution_type == "simulated":
            return BoxyWorldStateDetecting(self._world_state_detecting_lock)