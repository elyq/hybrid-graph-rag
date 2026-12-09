# Node: HSRParkArms._execute
# ID: HSRParkArms._execute_f9dfcdab
# Score: 0.8059672841764218
# Source: framework

    def _execute(self, desig):
        solutions = desig.reference()
        if solutions['cmd'] == 'park':
            _park_arms()