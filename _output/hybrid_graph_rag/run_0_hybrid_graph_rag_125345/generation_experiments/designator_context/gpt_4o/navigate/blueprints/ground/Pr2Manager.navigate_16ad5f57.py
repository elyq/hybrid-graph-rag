# Node: Pr2Manager.navigate
# ID: Pr2Manager.navigate_16ad5f57
# Score: 0.8541622161865234
# Source: framework

    def navigate(self):
        if ProcessModuleManager.execution_type == "simulated":
            return Pr2Navigation(self._navigate_lock)