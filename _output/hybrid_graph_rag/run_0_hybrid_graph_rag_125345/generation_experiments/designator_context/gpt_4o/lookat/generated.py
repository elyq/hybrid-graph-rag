# pylint: skip-file
# type: ignore

# Generated: LookAtAction
# Exemplar: All
# Valid: True

class LookAtAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be looked at
        """
        head: str
        """
        The head that should be used for looking
        """
        gaze_point: Pose
        """
        The point in the world at which the gaze should be directed
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            # Retrieve the target pose for looking
            target_pose = self.object_designator.pose

            # Transform the target pose to the map frame
            transformed_pose = self.object_designator.local_transformer.transform_pose(
                target_pose, "map"
            )

            # Perform the motion to look at the target pose
            MoveTCPMotion(transformed_pose, self.head).resolve().perform()

        def to_sql(self) -> ORMLookAtAction:
            return ORMLookAtAction(self.gaze_point)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)

            if self.gaze_point:
                position = Position(*self.gaze_point.position_as_list())
                orientation = Quaternion(*self.gaze_point.orientation_as_list())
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

    def __init__(self, object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object], head: str, gaze_point: Pose, resolver=None):
        super(LookAtAction, self).__init__(resolver)
        self.object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object] = object_designator_description
        self.head: str = head
        self.gaze_point: Pose = gaze_point

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.head, self.gaze_point)