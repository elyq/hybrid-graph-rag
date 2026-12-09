# pylint: skip-file
# type: ignore

# Generated: PickUpAction
# Exemplar: PlaceAction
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
        Arm that will be used to pick up the object
        """
        grasp_pose: Pose
        """
        Pose in the world where the object should be grasped
        """
        
        @with_tree
        def perform(self) -> None:
            PickUpMotion(
                object_desig=self.object_designator,
                arm=self.arm,
                target=self.grasp_pose,
            ).resolve().perform()

        def to_sql(self) -> ORMPickUpAction:
            return ORMPickUpAction(self.arm)

        def insert(self, session, *args, **kwargs) -> ORMPickUpAction:
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            if self.grasp_pose:
                position = Position(*self.grasp_pose.position_as_list())
                orientation = Quaternion(*self.grasp_pose.orientation_as_list())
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
        grasp_locations: List[Pose],
        arms: List[str],
        resolver=None,
    ):
        super(PickUpAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.grasp_locations: List[Pose] = grasp_locations
        self.arms: List[str] = arms

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.arms[0], self.grasp_locations[0])