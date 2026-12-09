# pylint: skip-file
# type: ignore

# Generated: PickUpAction
# Exemplar: All
# Valid: True

class PickUpAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be picked up
        """
        arm: str
        """
        Arm that should be used for picking up the object
        """
        target_location: Pose
        """
        Pose in the world at which the object should be picked up
        """
        grasp: str
        """
        The grasp that should be used for picking up the object. For example, 'left' or 'right'.
        """
        @with_tree
        def perform(self) -> None:
            MoveGripperMotion(
                gripper=self.arm, 
                motion="close"
            ).resolve().perform()
            MoveTCPMotion(
                self.object_designator.part_pose, 
                self.arm
            ).resolve().perform()
        def to_sql(self) -> Base:
            return ORMSetGripperAction(self.arm, "close")
        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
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
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        target_locations: List[Pose],
        arms: List[str],
        resolver=None,
    ):
        super(PickUpAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.target_locations: List[Pose] = target_locations
        self.arms: List[str] = arms

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.arms[0], self.target_locations[0], self.arms[0])