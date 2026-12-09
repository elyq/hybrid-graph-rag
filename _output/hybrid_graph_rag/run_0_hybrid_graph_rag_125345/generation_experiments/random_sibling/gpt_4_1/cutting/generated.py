# pylint: skip-file
# type: ignore

# Generated: CuttingAction
# Exemplar: PickUpAction
# Valid: True

class CuttingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be cut
        """
        tool: str
        """
        The tool that should be used for cutting
        """
        cutting_style: str
        """
        The cutting style that should be used. For example, 'slice' or 'dice'
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            # Store the object's data copy at execution
            self.object_at_execution = self.object_designator.data_copy()
            robot = BulletWorld.robot
            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object
            # Get grasp orientation and target pose
            grasp = robot_description.grasps.get_orientation_for_grasp(self.cutting_style)
            # oTm = Object Pose in Frame map
            oTm = object.get_pose()
            # Transform the object pose to the object frame, basically the origin of the object frame
            mTo = object.local_transformer.transform_to_object_frame(oTm, object)
            # Adjust the pose according to the special knowledge of the object designator
            adjusted_pose = self.object_designator.special_knowledge_adjustment_pose(
                self.cutting_style, mTo
            )
            # Transform the adjusted pose to the map frame
            adjusted_oTm = object.local_transformer.transform_pose(adjusted_pose, "map")
            # multiplying the orientation therefore "rotating" it, to get the correct orientation of the gripper
            ori = multiply_quaternions(
                [
                    adjusted_oTm.orientation.x,
                    adjusted_oTm.orientation.y,
                    adjusted_oTm.orientation.z,
                    adjusted_oTm.orientation.w,
                ],
                grasp,
            )

            # Set the orientation of the object pose by grasp in MAP
            adjusted_oTm.orientation.x = ori[0]
            adjusted_oTm.orientation.y = ori[1]
            adjusted_oTm.orientation.z = ori[2]
            adjusted_oTm.orientation.w = ori[3]

            # gripper_frame for the tool (e.g., knife)
            gripper_frame = robot.get_link_tf_frame(
                robot_description.get_tool_frame(self.tool)
            )
            # First rotate the gripper, so the further calculations makes sense
            tmp_for_rotate_pose = object.local_transformer.transform_pose(
                adjusted_oTm, gripper_frame
            )
            tmp_for_rotate_pose.pose.position.x = 0
            tmp_for_rotate_pose.pose.position.y = 0
            tmp_for_rotate_pose.pose.position.z = -0.1
            gripper_rotate_pose = object.local_transformer.transform_pose(
                tmp_for_rotate_pose, "map"
            )

            # Move to pre-cut pose (above the object)
            oTg = object.local_transformer.transform_pose(adjusted_oTm, gripper_frame)
            oTg.pose.position.z += 0.08  # raise above for pre-cut
            prepose = object.local_transformer.transform_pose(oTg, "map")

            BulletWorld.current_bullet_world.add_vis_axis(prepose)
            MoveTCPMotion(prepose, self.tool).resolve().perform()

            # Move to cutting pose (touching the object)
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_oTm)
            MoveTCPMotion(adjusted_oTm, self.tool).resolve().perform()

            # Perform the cutting motion (downward slice)
            cut_pose = object.local_transformer.transform_pose(adjusted_oTm, gripper_frame)
            cut_pose.pose.position.z -= 0.04  # move down to cut
            cut_pose_map = object.local_transformer.transform_pose(cut_pose, "map")
            BulletWorld.current_bullet_world.add_vis_axis(cut_pose_map)
            MoveTCPMotion(cut_pose_map, self.tool).resolve().perform()

            # Retract after cutting
            retract_pose = object.local_transformer.transform_pose(cut_pose, gripper_frame)
            retract_pose.pose.position.z += 0.08
            retract_pose_map = object.local_transformer.transform_pose(retract_pose, "map")
            BulletWorld.current_bullet_world.add_vis_axis(retract_pose_map)
            MoveTCPMotion(retract_pose_map, self.tool).resolve().perform()

            # Remove the vis axis from the world
            BulletWorld.current_bullet_world.remove_vis_axis()

        def to_sql(self) -> ORMCuttingAction:
            return ORMCuttingAction(self.tool, self.object_designator)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # try to create the object designator for the cutting tool and target
            if hasattr(self, "tool_at_execution") and self.tool_at_execution:
                tool_od = self.tool_at_execution.insert(
                    session,
                )
                action.tool = tool_od.id
            else:
                action.tool = None

            if hasattr(self, "object_at_execution") and self.object_at_execution:
                target_od = self.object_at_execution.insert(
                    session,
                )
                action.target = target_od.id
            else:
                action.target = None

            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        tool_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        target_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        super().__init__(resolver)
        self.tool_designator_description: ObjectDesignatorDescription = (
            tool_designator_description
        )
        self.target_designator_description: ObjectDesignatorDescription = (
            target_designator_description
        )
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps

    def ground(self) -> Action:
        obj_desig = (
            self.target_designator_description
            if isinstance(
                self.target_designator_description, ObjectDesignatorDescription.Object
            )
            else self.target_designator_description.resolve()
        )

        tool_desig = (
            self.tool_designator_description
            if isinstance(
                self.tool_designator_description, ObjectDesignatorDescription.Object
            )
            else self.tool_designator_description.resolve()
        )

        return self.Action(obj_desig, tool_desig, self.arms[0], self.grasps[0])