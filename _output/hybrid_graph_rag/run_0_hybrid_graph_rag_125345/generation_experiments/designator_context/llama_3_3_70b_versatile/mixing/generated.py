# pylint: skip-file
# type: ignore

# Generated: MixingAction
# Exemplar: All
# Valid: True

class MixingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be mixed
        """
        arm: str
        """
        Arm that should be used for mixing
        """
        tool: str
        """
        Tool to use for mixing
        """
        technique: str
        """
        Technique used to mix the object
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """
        @with_tree
        def perform(self) -> None:
            # Store the object's data copy at execution
            self.object_at_execution = self.object_designator.data_copy()

            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object
            robot = BulletWorld.robot

            # Get the mixing pose
            mixing_pose = self.object_designator.special_knowledge_get_mixing_pose()

            # Transform the mixing pose to the map frame
            mixing_pose_map = object.local_transformer.transform_pose(mixing_pose, "map")

            # Perform the motion to the mixing pose
            BulletWorld.current_bullet_world.add_vis_axis(mixing_pose_map)
            MoveTCPMotion(mixing_pose_map, self.arm).resolve().perform()

            # Perform the mixing motion
            MoveGripperMotion(motion="mix", gripper=self.arm).resolve().perform()

        def to_sql(self) -> Base:
            return ORMMixingAction(self.arm, self.technique)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            # try to create the object designator
            if self.object_at_execution:
                od = self.object_at_execution.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            if hasattr(self, 'target_location'):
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
        grasps: List[str],
        resolver=None,
    ):
        super(MixingAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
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

        return self.Action(obj_desig, self.arms[0], self.grasps[0], "mixing_tool", "mixing_technique")