# Node: PR2MoveJoints._execute
# ID: PR2MoveJoints._execute_16ad5f57
# Score: 0.8279606409701643
# Source: framework

    def _execute(self, desig: MoveJointsMotion.Motion):
        robot = BulletWorld.robot
        robot.set_joint_states(dict(zip(desig.names, desig.positions)))