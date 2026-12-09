# pylint: skip-file
# type: ignore

# Generated: PlaceAction
# Exemplar: All
# Valid: True

class PlaceAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be placed
        """
        target_location: Pose
        """
        The target pose where the object should be placed
        """
        arm: str
        """
        The arm that should be used for placing the object
        """
        grasp: str
        """
        The grasp that should be used. For example, 'left' or 'right'
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity.
        It is not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            PlaceMotion(
                object=self.object_designator,
                target=self.target_location,
                arm=self.arm
            ).resolve().perform()
            MoveGripperMotion(
                gripper=self.arm,
                motion="open"
            ).resolve().perform()

        def to_sql(self):
            return ORMPlaceAction(self.arm, self.grasp)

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

            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object],
        target_location: Pose,
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object] = object_designator_description
        self.target_location: Pose = target_location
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
        target = (
            self.target_location
            if not hasattr(self.target_location, "resolve")
            else self.target_location.resolve()
        )
        arm = self.arms[0] if self.arms else None
        grasp = self.grasps[0] if self.grasps else None
        return self.Action(obj_desig, target, arm, grasp)