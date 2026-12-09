# Node: Pr2MoveTCP._execute
# ID: Pr2MoveTCP._execute_16ad5f57
# Score: 0.834348050248434
# Source: framework

    def _execute(self, desig: MoveTCPMotion.Motion):
        target = desig.target
        robot = BulletWorld.robot

        _move_arm_tcp(target, robot, desig.arm)