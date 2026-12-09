# Node: ProcessModuleManager.world_state_detecting
# ID: ProcessModuleManager.world_state_detecting_bd922cf3
# Score: 0.7527735076822646
# Source: framework

    def world_state_detecting(self) -> Type[ProcessModule]:
        raise NotImplementedError(
            f"There are no Process Modules for '{inspect.currentframe().f_code.co_name}' for robot '{self.robot_name}'")