# pylint: skip-file
# type: ignore

# Generated: TransportAction
# Exemplar: All
# Valid: True

class TransportAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be transported
        """
        arm: str
        """
        The arm that should be used for transporting the object
        """
        target_location: Pose
        """
        Pose in the world to which the object should be transported
        """
        grasp: str
        """
        The grasp that should be used for transporting the object. For example, 'left' or 'right'
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            TransportMotion(
                object_desig=self.object_designator,
                arm=self.arm,
                target=self.target_location,
            ).resolve().perform()

        def to_sql(self):
            return ORMTransportAction(self.arm, self.grasp)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(
                    session,
                )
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
        target_locations: List[Pose],
        arms: List[str],
        resolver=None,
    ):
        super(TransportAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = object_designator_description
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

        return self.Action(obj_desig, self.arms[0], self.target_locations[0], None)

    def __iter__(self):
        for arm in self.arms:
            for target_location in self.target_locations:
                obj_desig = (
                    self.object_designator_description
                    if isinstance(
                        self.object_designator_description, ObjectDesignatorDescription.Object
                    )
                    else self.object_designator_description.resolve()
                )
                yield self.Action(obj_desig, arm, target_location, None)