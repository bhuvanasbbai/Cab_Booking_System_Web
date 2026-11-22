
def calculate_fare(distance_km, rate_per_km):
    """
    Calculate estimated cab fare.
    """

    fare = distance_km * rate_per_km

    return round(fare, 2)
