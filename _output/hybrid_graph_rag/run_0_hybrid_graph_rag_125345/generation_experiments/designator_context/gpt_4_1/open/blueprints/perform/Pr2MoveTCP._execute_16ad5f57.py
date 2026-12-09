# Node: Pr2MoveTCP._execute
# ID: Pr2MoveTCP._execute_16ad5f57
# Score: 0.7616388549438475
# Source: framework

    def _execute(self, desig: MoveTCPMotion.Motion):
        target = desig.target
        robot = BulletWorld.robot

        _move_arm_tcp(target, robot, desig.arm)