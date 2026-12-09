#! pylint: skip-file
# type: ignore

class TransportAction(ActionDesignatorDescription):
    """
    Designator to let the robot transport (carry) an object from one location to another.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object to be transported.
        """
        arm: str
        """
        The arm that should be used for transporting the object.
        """
        target_location: Pose
        """
        The target pose where the object should be transported to.
        """

        object_at_execution: Optional[ObjectDesignatorDescription.Object] = (
            dataclasses.field(init=False)
        )
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            """
            Perform the transport action: move to the target location while holding the object.
            """
            # Store the object's data copy at execution
            self.object_at_execution = self.object_designator.data_copy()
            # Move the robot (with the object) to the target location
            MoveMotion(self.target_location).resolve().perform()

        def to_sql(self) -> ORMTransportAction:
            return ORMTransportAction(self.arm)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)

            if self.object_at_execution:
                od = self.object_at_execution.insert(session)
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
        """
        Create an Action Description to transport an object to a target location.

        :param object_designator_description: Description of object to transport.
        :param target_locations: List of possible positions/orientations to transport the object to.
        :param arms: List of possible arms to use.
        :param resolver: Grounding method to resolve this designator.
        """
        super(TransportAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.target_locations: List[Pose] = target_locations
        self.arms: List[str] = arms

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entries from the list of possible entries.

        :return: A performable designator
        """
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.arms[0], self.target_locations[0])