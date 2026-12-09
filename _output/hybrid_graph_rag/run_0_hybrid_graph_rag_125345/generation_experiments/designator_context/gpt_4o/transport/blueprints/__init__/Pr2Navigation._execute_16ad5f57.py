# Node: Pr2Navigation._execute
# ID: Pr2Navigation._execute_16ad5f57
# Score: 0.7707758560999696
# Source: framework

    def _execute(self, desig: MoveMotion.Motion):
        robot = BulletWorld.robot
        robot.set_pose(desig.target)