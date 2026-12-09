# Node: DonbotPlace._execute
# ID: DonbotPlace._execute_3218db3f
# Score: 0.8158926087850242
# Source: framework

    def _execute(self, desig):
        solution = desig.reference()
        if solution['cmd'] == 'place':
            object = solution['object']
            robot = BulletWorld.robot
            inv = p.calculateInverseKinematics(robot.id, robot.get_link_id(solution['gripper']), solution['target'],
                                               maxNumIterations=100)
            helper._apply_ik(robot, inv)
            robot.detach(object)
            time.sleep(0.5)