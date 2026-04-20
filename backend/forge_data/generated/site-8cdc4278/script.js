// Smooth scrolling for navigation links
document.querySelectorAll('nav ul li a').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();

        document.querySelector(this.getAttribute('href')).scrollIntoView({
            behavior: 'smooth'
        });
    });
});

// Basic form submission handling
const contactForm = document.getElementById('contactForm');
if (contactForm) {
    contactForm.addEventListener('submit', function(e) {
        e.preventDefault(); // Prevent actual form submission

        // In a real application, you would send this data to a server
        // For a static site, we'll just log it and show a simple alert/message

        const name = this.elements['name'].value;
        const email = this.elements['email'].value;
        const message = this.elements['message'].value;

        console.log('Form Submitted!');
        console.log('Name:', name);
        console.log('Email:', email);
        console.log('Message:', message);

        alert('Thank you for your message! We will get back to you shortly.');

        // Optionally, clear the form
        this.reset();
    });
}