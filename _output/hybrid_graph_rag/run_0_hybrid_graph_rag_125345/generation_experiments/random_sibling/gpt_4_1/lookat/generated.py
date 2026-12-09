# pylint: skip-file
# type: ignore

# Generated: LookAtAction
# Exemplar: PlaceAction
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
        Head or camera to be used for looking
        """
        target_pose: Pose
        """
        Pose in the world at which the robot should look
        """

        @with_tree
        def perform(self) -> None:
            LookAtMotion(
                object_desig=self.object_designator,
                target=self.target_pose,
            ).resolve().perform()

        def to_sql(self) -> ORMLookAtAction:
            return ORMLookAtAction(self.target_pose)

        def insert(self, session, *args, **kwargs) -> ORMLookAtAction:
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            if self.target_pose:
                position = Position(*self.target_pose.position_as_list())
                orientation = Quaternion(*self.target_pose.orientation_as_list())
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
        target_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        target_poses: List[Pose],
        cameras: List[str],
        resolver=None,
    ):
        super(LookAtAction, self).__init__(resolver)
        self.target_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = target_designator_description
        self.target_poses: List[Pose] = target_poses
        self.cameras: List[str] = cameras

    def ground(self) -> Action:
        obj_desig = (
            self.target_designator_description
            if isinstance(
                self.target_designator_description, ObjectDesignatorDescription.Object
            )
            else self.target_designator_description.resolve()
        )

        return self.Action(
            object_designator=obj_desig,
            head=self.cameras[0],
            target_pose=self.target_poses[0]
        )