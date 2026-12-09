# pylint: skip-file
# type: ignore

# Generated: DetectAction
# Exemplar: PlaceAction
# Valid: True

class DetectAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object to be detected
        """
        sensor: str
        """
        Sensor to be used for detecting the object
        """
        detection_area: Pose
        """
        Pose in the world where the detection should be performed
        """
        
        @with_tree
        def perform(self) -> None:
            DetectMotion(
                object_desig=self.object_designator,
                sensor=self.sensor,
                area=self.detection_area,
            ).resolve().perform()

        def to_sql(self) -> ORMDetectAction:
            return ORMDetectAction(self.sensor)

        def insert(self, session, *args, **kwargs) -> ORMDetectAction:
            action = super().insert(session)

            if self.object_designator:
                od = self.object_designator.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            if self.detection_parameters:
                parameters = DetectionParameters(*self.detection_parameters.as_list())
                session.add(parameters)
                session.commit()
                action.parameters = parameters.id
            else:
                action.parameters = None

            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        detection_methods: List[str],
        sensors: List[str],
        resolver=None,
    ):
        super(DetectAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.detection_methods: List[str] = detection_methods
        self.sensors: List[str] = sensors

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(obj_desig, self.sensors[0], self.detection_areas[0])