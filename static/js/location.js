
function getPickupLocation() {

    const status = document.getElementById("pickupStatus");

    if (!navigator.geolocation) {
        status.innerText = "GPS is not supported by this browser.";
        return;
    }

    status.innerText = "Getting your current location...";

    navigator.geolocation.getCurrentPosition(

        function(position) {

            const latitude = position.coords.latitude;
            const longitude = position.coords.longitude;

            document.getElementById("pickup_latitude").value = latitude;
            document.getElementById("pickup_longitude").value = longitude;

            document.getElementById("pickup_location").value =
                "Current GPS Location";

            status.innerText =
                "Pickup location captured successfully.";

        },

        function(error) {

            status.innerText =
                "Unable to get location. Allow location permission and try again.";

        },

        {
            enableHighAccuracy: true,
            timeout: 15000
        }
    );
}


async function getDropLocation() {

    const address = document.getElementById("drop_address").value.trim();
    const status = document.getElementById("dropStatus");

    if (!address) {
        status.innerText = "Please enter a destination address.";
        return;
    }

    status.innerText = "Finding destination coordinates...";

    try {

        const url =
            "https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&countrycodes=in&q="
            + encodeURIComponent(address);

        const response = await fetch(url);

        if (!response.ok) {
            throw new Error("Location service unavailable");
        }

        const data = await response.json();

        if (data.length === 0) {
            status.innerText = "Destination not found. Try another address.";
            return;
        }

        const latitude = parseFloat(data[0].lat);
        const longitude = parseFloat(data[0].lon);

        document.getElementById("drop_latitude").value = latitude;
        document.getElementById("drop_longitude").value = longitude;

        document.getElementById("drop_location").value = data[0].display_name;

        status.innerText = "Destination coordinates captured successfully.";

    } catch (error) {

        status.innerText =
            "Could not find destination. Check your internet connection and try again.";

    }
}
