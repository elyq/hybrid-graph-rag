# pylint: skip-file
# type: ignore

# Generated: OpenAction
# Exemplar: PlaceAction
# Valid: True

class OpenAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be opened
        """
        arm: str
        """
        Arm that is currently used to open the object
        """
        open_position: Pose
        """
        Pose in the world where the object should be opened
        """
        
        @with_tree
        def perform(self) -> None:
            OpenMotion(
                object_desig=self.object_designator,
                arm=self.arm,
            ).resolve().perform()

        def to_sql(self) -> ORMOpenAction:
            return ORMOpenAction(self.arm)

        def insert(self, session, *args, **kwargs) -> ORMOpenAction:
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            if self.grasp:
                grasp = Grasp(*self.grasp.as_list())
                session.add(grasp)
                session.commit()
                action.grasp = grasp.id
            else:
                action.grasp = None

            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        opening_direction: List[float],
        arms: List[str],
        resolver=None,
    ):
        super(OpenAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.opening_direction: List[float] = opening_direction
        self.arms: List[str] = arms

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.arms[0])