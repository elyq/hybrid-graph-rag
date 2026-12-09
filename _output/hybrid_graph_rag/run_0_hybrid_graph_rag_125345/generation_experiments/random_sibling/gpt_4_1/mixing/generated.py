# pylint: skip-file
# type: ignore

# Generated: MixingAction
# Exemplar: PickUpAction
# Valid: True

class MixingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be picked up
        """
        arm: str
        """
        The arm that should be used for pick up
        """
        grasp: str
        """
        The grasp that should be used. For example, 'left' or 'right'
        """
        container_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the container in which mixing should occur
        """
        tool: str
        """
        The tool that should be used for mixing (e.g., 'spoon', 'whisk')
        """
        ingredient_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the ingredient to be mixed
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        container_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False, default=None)
        """
        The container at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        ingredient_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False, default=None)
        """
        The ingredient at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            # Store the bowl and spoon data copies at execution
            self.container_at_execution = self.container_designator.data_copy()
            self.ingredient_at_execution = self.ingredient_designator.data_copy()
            robot = BulletWorld.robot

            # Retrieve bowl and spoon objects from designators
            bowl = self.container_designator.bullet_world_object
            spoon = self.tool  # tool is a string, so we assume tool designator is available elsewhere

            # Get grasp orientation for the spoon
            grasp = robot_description.grasps.get_orientation_for_grasp(self.grasp)

            # Get the pose of the spoon
            sTm = self.object_designator.bullet_world_object.get_pose()
            sTo = self.object_designator.bullet_world_object.local_transformer.transform_to_object_frame(sTm, self.object_designator.bullet_world_object)
            adjusted_spoon_pose = self.object_designator.special_knowledge_adjustment_pose(
                self.grasp, sTo
            )
            adjusted_sTm = self.object_designator.bullet_world_object.local_transformer.transform_pose(adjusted_spoon_pose, "map")
            ori = multiply_quaternions(
                [
                    adjusted_sTm.orientation.x,
                    adjusted_sTm.orientation.y,
                    adjusted_sTm.orientation.z,
                    adjusted_sTm.orientation.w,
                ],
                grasp,
            )
            adjusted_sTm.orientation.x = ori[0]
            adjusted_sTm.orientation.y = ori[1]
            adjusted_sTm.orientation.z = ori[2]
            adjusted_sTm.orientation.w = ori[3]

            gripper_frame = robot.get_link_tf_frame(
                robot_description.get_tool_frame(self.arm)
            )
            tmp_for_rotate_pose = self.object_designator.bullet_world_object.local_transformer.transform_pose(
                adjusted_sTm, gripper_frame
            )
            tmp_for_rotate_pose.pose.position.x = 0
            tmp_for_rotate_pose.pose.position.y = 0
            tmp_for_rotate_pose.pose.position.z = -0.1
            gripper_rotate_pose = self.object_designator.bullet_world_object.local_transformer.transform_pose(
                tmp_for_rotate_pose, "map"
            )

            # Move to pre-grasp pose for spoon
            oTg = self.object_designator.bullet_world_object.local_transformer.transform_pose(adjusted_sTm, gripper_frame)
            oTg.pose.position.x -= 0.1
            prepose = self.object_designator.bullet_world_object.local_transformer.transform_pose(oTg, "map")

            BulletWorld.current_bullet_world.add_vis_axis(prepose)
            MoveTCPMotion(prepose, self.arm).resolve().perform()
            MoveGripperMotion(motion="open", gripper=self.arm).resolve().perform()

            # Grasp the spoon
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_sTm)
            MoveTCPMotion(adjusted_sTm, self.arm).resolve().perform()
            adjusted_sTm.pose.position.z += 0.03
            MoveGripperMotion(motion="close", gripper=self.arm).resolve().perform()
            tool_frame = robot_description.get_tool_frame(self.arm)
            robot.attach(self.object_designator.bullet_world_object, tool_frame)

            # Lift the spoon
            BulletWorld.current_bullet_world.add_vis_axis(adjusted_sTm)
            MoveTCPMotion(adjusted_sTm, self.arm).resolve().perform()

            # Move spoon to bowl for mixing
            bowl_pose = self.container_designator.bullet_world_object.get_pose()
            bowl_frame = self.container_designator.bullet_world_object.local_transformer.transform_pose(bowl_pose, gripper_frame)
            bowl_frame.pose.position.z += 0.1  # above the bowl
            mixing_pose = self.container_designator.bullet_world_object.local_transformer.transform_pose(bowl_frame, "map")

            BulletWorld.current_bullet_world.add_vis_axis(mixing_pose)
            MoveTCPMotion(mixing_pose, self.arm).resolve().perform()

            # Simulate mixing motion (e.g., small circular movement)
            for _ in range(3):
                mixing_pose.pose.position.x += 0.02
                MoveTCPMotion(mixing_pose, self.arm).resolve().perform()
                mixing_pose.pose.position.y += 0.02
                MoveTCPMotion(mixing_pose, self.arm).resolve().perform()
                mixing_pose.pose.position.x -= 0.02
                MoveTCPMotion(mixing_pose, self.arm).resolve().perform()
                mixing_pose.pose.position.y -= 0.02
                MoveTCPMotion(mixing_pose, self.arm).resolve().perform()

            # Remove the vis axis from the world
            BulletWorld.current_bullet_world.remove_vis_axis()

        def to_sql(self) -> ORMMixingAction:
            return ORMMixingAction(self.tool, getattr(self, "duration", None))

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # try to create the tool and ingredient designators
            if getattr(self, "object_at_execution", None):
                tool_od = self.object_at_execution.insert(session)
                action.tool = tool_od.id
            else:
                action.tool = None

            if getattr(self, "ingredient_at_execution", None):
                ingredient_od = self.ingredient_at_execution.insert(session)
                action.ingredient = ingredient_od.id
            else:
                action.ingredient = None

            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object],
        container_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object],
        ingredient_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object],
        tool: str,
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = object_designator_description
        self.container_designator_description: ObjectDesignatorDescription = container_designator_description
        self.ingredient_designator_description: ObjectDesignatorDescription = ingredient_designator_description
        self.tool: str = tool
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        container_desig = (
            self.container_designator_description
            if isinstance(
                self.container_designator_description, ObjectDesignatorDescription.Object
            )
            else self.container_designator_description.resolve()
        )
        ingredient_desig = (
            self.ingredient_designator_description
            if isinstance(
                self.ingredient_designator_description, ObjectDesignatorDescription.Object
            )
            else self.ingredient_designator_description.resolve()
        )
        arm = self.arms[0] if self.arms else ""
        grasp = self.grasps[0] if self.grasps else ""
        return self.Action(
            object_designator=obj_desig,
            arm=arm,
            grasp=grasp,
            container_designator=container_desig,
            tool=self.tool,
            ingredient_designator=ingredient_desig,
        )