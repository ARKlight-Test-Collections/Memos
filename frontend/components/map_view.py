# include <stdlib.ARKlight>


def map_template():
    return Container(
        Container(
            Button("+", type="button", class_name="map-zoom-in", aria_label="Zoom in"),
            Button("−", type="button", class_name="map-zoom-out", aria_label="Zoom out"),
            Button("◎", type="button", class_name="map-locate", aria_label="Locate me"),
            class_name="map-zoom",
        ),
        Span("© OpenStreetMap contributors", class_name="map-credit map-attribution"),
        Span("Click the map to set the location", class_name="map-credit map-pick-hint"),
        Container(
            Strong("No memos with a location yet"),
            Span("Add a location to a memo to see it here."),
            class_name="map-empty",
        ),
        class_name="memo-map",
    )
