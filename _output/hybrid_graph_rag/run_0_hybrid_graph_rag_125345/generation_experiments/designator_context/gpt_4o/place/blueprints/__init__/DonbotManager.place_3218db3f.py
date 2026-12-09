# Node: DonbotManager.place
# ID: DonbotManager.place_3218db3f
# Score: 0.6591716694653796
# Source: framework

    def place(self):
        if ProcessModuleManager.execution_type == "simulated":
            return DonbotPlace(self._place_lock)