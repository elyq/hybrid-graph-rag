# Node: DonbotParkArms._execute
# ID: DonbotParkArms._execute_3218db3f
# Score: 0.8076020782726618
# Source: framework

    def _execute(self, desig):
        solutions = desig.reference()
        if solutions['cmd'] == 'park':
            _park_arms()