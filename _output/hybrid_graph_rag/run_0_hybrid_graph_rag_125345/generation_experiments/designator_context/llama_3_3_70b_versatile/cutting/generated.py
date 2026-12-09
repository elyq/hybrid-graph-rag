# pylint: skip-file
# type: ignore

# Generated: CuttingAction
# Exemplar: All
# Valid: True

class CuttingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be cut
        """
        arm: str
        """
        Arm that should be used for cutting
        """
        target_location: Pose
        """
        Pose in the world at which the cutting action should be performed
        """
        cutting_tool: str
        """
        The cutting tool that should be used for the action
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        @with_tree
        def perform(self) -> None:
            robot = BulletWorld.robot
            object = self.object_designator.bullet_world_object
            grasp = robot_description.grasps.get_orientation_for_grasp(self.grasp)
            oTm = object.get_pose()
            mTo = object.local_transformer.transform_to_object_frame(oTm, object)
            adjusted_pose = self.object_designator.special_knowledge_adjustment_pose(
                self.grasp, mTo
            )
            adjusted_oTm = object.local_transformer.transform_pose(adjusted_pose, "map")
            ori = multiply_quaternions(
                [
                    adjusted_oTm.orientation.x,
                    adjusted_oTm.orientation.y,
                    adjusted_oTm.orientation.z,
                    adjusted_oTm.orientation.w,
                ],
                grasp,
            )
            adjusted_oTm.orientation.x = ori[0]
            adjusted_oTm.orientation.y = ori[1]
            adjusted_oTm.orientation.z = ori[2]
            adjusted_oTm.orientation.w = ori[3]
            gripper_frame = robot.get_link_tf_frame(
                robot_description.get_tool_frame(self.arm)
            )
            tmp_for_rotate_pose = object.local_transformer.transform_pose(
                adjusted_oTm, gripper_frame
            )
            tmp_for_rotate_pose.pose.position.x = 0
            tmp_for_rotate_pose.pose.position.y = 0
            tmp_for_rotate_pose.pose.position.z = -0.1
            gripper_rotate_pose = object.local_transformer.transform_pose(
                tmp_for_rotate_pose, "map"
            )
            MoveTCPMotion(gripper_rotate_pose, self.arm).resolve().perform()
            oTg = object.local_transformer.transform_pose(adjusted_oTm, gripper_frame)
            oTg.pose.position.x -= 0.1  
            prepose = object.local_transformer.transform_pose(oTg, "map")
            BulletWorld.current_bullet_world.add_vis_axis(prepose)
            MoveTCPMotion(prepose, self.arm).resolve().perform()
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_oTm)
            MoveTCPMotion(adjusted_oTm, self.arm).resolve().perform()
            adjusted_oTm.pose.position.z += 0.03
            MoveGripperMotion(motion="close", gripper=self.arm).resolve().perform()
            tool_frame = robot_description.get_tool_frame(self.arm)
            robot.attach(object, tool_frame)
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_oTm)
            MoveTCPMotion(adjusted_oTm, self.arm).resolve().perform()
            BulletWorld.current_bullet_world.remove_vis_axis()
        def to_sql(self) -> ORMCuttingAction:
            return ORMCuttingAction(self.arm, self.cutting_tool)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs) -> Base:
            action = super().insert(session)
            if self.object_designator:
                od = self.object_designator.insert(session)
                action.object = od.id
            else:
                action.object = None

            if self.target_location:
                position = Position(*self.target_location.position_as_list())
                orientation = Quaternion(*self.target_location.orientation_as_list())
                session.add(position)
                session.add(orientation)
                session.commit()
                action.position = position.id
                action.orientation = orientation.id
            else:
                action.position = None
                action.orientation = None

            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        cutting_tool: str,
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = object_designator_description
        self.arms: List[str] = arms
        self.cutting_tool: str = cutting_tool

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.arms[0], None, None, self.cutting_tool)