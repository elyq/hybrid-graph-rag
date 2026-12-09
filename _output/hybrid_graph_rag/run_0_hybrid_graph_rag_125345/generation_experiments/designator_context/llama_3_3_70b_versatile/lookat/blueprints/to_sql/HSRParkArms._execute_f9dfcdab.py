# Node: HSRParkArms._execute
# ID: HSRParkArms._execute_f9dfcdab
# Score: 0.7803196719518686
# Source: framework

    def _execute(self, desig):
        solutions = desig.reference()
        if solutions['cmd'] == 'park':
            _park_arms()