class transportAction(ActionDesignatorDescription):
    """
    ActionDesignatorDescription for transporting a box from its current location to a target location.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        box: ObjectDesignatorDescription
        target_location: LocationDesignatorDescription
        arm: Arms = Arms.RIGHT  # Default to right arm

        @with_tree
        def perform(self) -> Any:
            # Park arms before starting
            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()

            # Move torso up for better reach
            MoveTorsoActionDescription([TorsoState.HIGH]).resolve().perform()

            # Navigate to the box
            pickup_pose = CostmapLocation(
                target=self.box,
                reachable_for=ObjectDesignatorDescription(names=["pr2"]),
                reachable_arm=self.arm
            )
            NavigateActionDescription(target_location=pickup_pose).resolve().perform()

            # Grasp the box
            grasp_description = GraspDescription(
                ApproachDirection.FRONT,
                VerticalAlignment.NoAlignment,
                False
            )
            PickUpActionDescription(
                object_designator=self.box,
                arm=[self.arm],
                grasp_description=grasp_description
            ).resolve().perform()

            # Park arms after pick up
            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()

            # Navigate to the target location
            place_stand = CostmapLocation(
                self.target_location,
                reachable_for=ObjectDesignatorDescription(names=["pr2"]),
                reachable_arm=[self.arm],
                object_in_hand=self.box.resolve()
            )
            NavigateActionDescription(target_location=place_stand).resolve().perform()

            # Place the box
            PlaceActionDescription(
                self.box,
                target_location=self.target_location,
                arm=[self.arm]
            ).resolve().perform()

            # Park arms after placing
            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()

        def to_sql(self) -> ORMtransportAction:
            return ORMtransportAction(
                box=self.box,
                target_location=self.target_location,
                arm=self.arm
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            orm_action = self.to_sql()
            session.add(orm_action)
            session.commit()
            return orm_action

    def __init__(self, box: ObjectDesignatorDescription, target_location: LocationDesignatorDescription, arm: Arms = Arms.RIGHT, resolver=None):
        super(transportAction, self).__init__(resolver)
        self.box = box
        self.target_location = target_location
        self.arm = arm

    def ground(self) -> Action:
        return self.Action(
            self.box.resolve(),
            self.target_location.resolve(),
            self.arm
        )

    def __iter__(self):
        yield self.box
        yield self.target_location