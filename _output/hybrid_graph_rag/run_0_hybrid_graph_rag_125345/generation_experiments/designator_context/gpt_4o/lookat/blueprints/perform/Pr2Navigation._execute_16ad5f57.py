# Node: Pr2Navigation._execute
# ID: Pr2Navigation._execute_16ad5f57
# Score: 0.8255606132924296
# Source: framework

    def _execute(self, desig: MoveMotion.Motion):
        robot = BulletWorld.robot
        robot.set_pose(desig.target)