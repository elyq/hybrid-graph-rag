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
        Object designator describing the object or location to look at
        """
        head: str
        """
        The head or camera that should be used to look
        """
        look_at_pose: Pose
        """
        The pose in the world to look at
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = dataclasses.field(init=False)
        """
        The object or location at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            MoveArmJointsMotion(
                head_config=self.look_at_pose
            ).resolve().perform()

        def to_sql(self):
            return ORMLookAtAction(self.look_at_pose)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)

            if self.look_at_pose:
                position = Position(*self.look_at_pose.position_as_list())
                orientation = Quaternion(*self.look_at_pose.orientation_as_list())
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
        object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object],
        heads: List[str],
        look_at_poses: List[Pose],
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description = object_designator_description
        self.heads = heads
        self.look_at_poses = look_at_poses

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        head = self.heads[0] if self.heads else None
        look_at_pose = self.look_at_poses[0] if self.look_at_poses else None
        return self.Action(obj_desig, head, look_at_pose)