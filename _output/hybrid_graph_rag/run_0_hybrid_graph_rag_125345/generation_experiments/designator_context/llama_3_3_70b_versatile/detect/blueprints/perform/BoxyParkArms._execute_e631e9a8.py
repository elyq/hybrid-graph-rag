# Node: BoxyParkArms._execute
# ID: BoxyParkArms._execute_e631e9a8
# Score: 0.8863255977630615
# Source: framework

    def _execute(self, desig):
        solutions = desig.reference()
        if solutions['cmd'] == 'park':
            _park_arms()