# Node: DonbotPickUp._execute
# ID: DonbotPickUp._execute_3218db3f
# Score: 0.7840559604266364
# Source: framework

    def _execute(self, desig):
        solution = desig.reference()
        if solution['cmd'] == 'pick':
            object = solution['object']
            robot = BulletWorld.robot
            target = object.get_position()
            inv = p.calculateInverseKinematics(robot.id, robot.get_link_id(solution['gripper']), target,
                                               maxNumIterations=100)
            helper._apply_ik(robot, inv)
            robot.attach(object, solution['gripper'])
            time.sleep(0.5)