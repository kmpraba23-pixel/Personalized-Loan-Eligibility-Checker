// ==============================
// Sticky Navbar
// ==============================

window.addEventListener("scroll", function () {

    const navbar = document.querySelector(".navbar");

    if (window.scrollY > 80) {

        navbar.style.background = "#005bea";
        navbar.style.boxShadow = "0 5px 20px rgba(0,0,0,0.2)";
        navbar.style.padding = "12px 0";

    }

    else {

        navbar.style.background = "rgba(255,255,255,.15)";
        navbar.style.boxShadow = "none";
        navbar.style.padding = "18px 0";

    }

});


// ==============================
// Smooth Scroll
// ==============================

document.querySelectorAll('a[href^="#"]').forEach(anchor => {

    anchor.addEventListener("click", function(e){

        e.preventDefault();

        const target = document.querySelector(this.getAttribute("href"));

        if(target){

            target.scrollIntoView({

                behavior:"smooth"

            });

        }

    });

});


// ==============================
// Fade-in Animation
// ==============================

const observer = new IntersectionObserver(entries => {

    entries.forEach(entry => {

        if(entry.isIntersecting){

            entry.target.classList.add("show");

        }

    });

});

document.querySelectorAll(".feature-card,.about,#contact").forEach(el=>{

    el.classList.add("hidden");

    observer.observe(el);

});


// ==============================
// Hero Image Rotation
// ==============================

const hero = document.querySelector(".hero-image");

let angle = 0;

setInterval(()=>{

    angle += 1;

    hero.style.transform = `rotate(${Math.sin(angle/20)*2}deg)`;

},80);


// ==============================
// Counter Animation
// ==============================

const counters = document.querySelectorAll(".counter");

counters.forEach(counter=>{

    counter.innerText="0";

    const updateCounter=()=>{

        const target=+counter.getAttribute("data-target");

        const count=+counter.innerText;

        const increment=target/100;

        if(count<target){

            counter.innerText=Math.ceil(count+increment);

            setTimeout(updateCounter,20);

        }

        else{

            counter.innerText=target;

        }

    }

    updateCounter();

});


// ==============================
// Button Hover Effect
// ==============================

const buttons=document.querySelectorAll(".btn");

buttons.forEach(btn=>{

    btn.addEventListener("mouseenter",()=>{

        btn.style.transform="scale(1.05)";

    });

    btn.addEventListener("mouseleave",()=>{

        btn.style.transform="scale(1)";

    });

});
// ==============================
// Show / Hide Password
// ==============================

// ==============================
// ADMIN FILTERS
// ==============================

// Admin Users Search Filter
document.addEventListener('DOMContentLoaded', function() {
    const userSearchForm = document.getElementById('userSearchForm');
    if (userSearchForm) {
        userSearchForm.addEventListener('submit', function(e) {
            e.preventDefault();
            const searchInput = this.querySelector('input[name="search"]');
            if (searchInput && searchInput.value.trim()) {
                window.location.href = `?search=${encodeURIComponent(searchInput.value)}`;
            } else {
                window.location.href = window.location.pathname;
            }
        });
    }

    // Admin Applications Filters
    const appFilterForm = document.getElementById('appFilterForm');
    if (appFilterForm) {
        const submitBtn = appFilterForm.querySelector('button[type="submit"]');
        
        appFilterForm.addEventListener('change', function() {
            if (submitBtn) {
                submitBtn.click();
            }
        });
        
        appFilterForm.addEventListener('submit', function(e) {
            e.preventDefault();
            const search = this.querySelector('input[name="search"]')?.value || '';
            const status = this.querySelector('select[name="status"]')?.value || '';
            const loanType = this.querySelector('select[name="loan_type"]')?.value || '';
            
            let url = window.location.pathname + '?';
            const params = [];
            
            if (search.trim()) params.push(`search=${encodeURIComponent(search)}`);
            if (status) params.push(`status=${encodeURIComponent(status)}`);
            if (loanType) params.push(`loan_type=${encodeURIComponent(loanType)}`);
            
            url += params.join('&');
            window.location.href = url || window.location.pathname;
        });
    }

    // Admin Banks Filters
    const bankFilterForm = document.getElementById('bankFilterForm');
    if (bankFilterForm) {
        const submitBtn = bankFilterForm.querySelector('button[type="submit"]');
        
        bankFilterForm.addEventListener('change', function() {
            if (submitBtn) {
                submitBtn.click();
            }
        });
        
        bankFilterForm.addEventListener('submit', function(e) {
            e.preventDefault();
            const search = this.querySelector('input[name="search"]')?.value || '';
            const loanType = this.querySelector('select[name="loan_type"]')?.value || '';
            const status = this.querySelector('select[name="status"]')?.value || '';
            
            let url = window.location.pathname + '?';
            const params = [];
            
            if (search.trim()) params.push(`search=${encodeURIComponent(search)}`);
            if (loanType) params.push(`loan_type=${encodeURIComponent(loanType)}`);
            if (status) params.push(`status=${encodeURIComponent(status)}`);
            
            url += params.join('&');
            window.location.href = url || window.location.pathname;
        });
    }

    // Loan History Filters
    const historyFilterForm = document.getElementById('historyFilterForm');
    if (historyFilterForm) {
        const submitBtn = historyFilterForm.querySelector('button[type="submit"]');
        
        historyFilterForm.addEventListener('change', function() {
            if (submitBtn) {
                submitBtn.click();
            }
        });
    }
});

// Clear Filter Function
function clearFilters() {
    window.location.href = window.location.pathname;
}

// Reset Filter Form
function resetFilterForm(formId) {
    const form = document.getElementById(formId);
    if (form) {
        form.reset();
        window.location.href = window.location.pathname;
    }
}

const password = document.getElementById("password");
const togglePassword = document.getElementById("togglePassword");

if (password && togglePassword) {

    togglePassword.addEventListener("click", function () {

        const icon = this.querySelector("i");

        if (password.type === "password") {

            password.type = "text";

            icon.classList.remove("bi-eye-slash");

            icon.classList.add("bi-eye");

        } else {

            password.type = "password";

            icon.classList.remove("bi-eye");

            icon.classList.add("bi-eye-slash");

        }

    });

}

const confirmPassword = document.getElementById("confirmPassword");
const toggleConfirmPassword = document.getElementById("toggleConfirmPassword");

if (confirmPassword && toggleConfirmPassword) {

    toggleConfirmPassword.addEventListener("click", function () {

        const icon = this.querySelector("i");

        if (confirmPassword.type === "password") {

            confirmPassword.type = "text";

            icon.classList.remove("bi-eye-slash");

            icon.classList.add("bi-eye");

        } else {

            confirmPassword.type = "password";

            icon.classList.remove("bi-eye");

            icon.classList.add("bi-eye-slash");

        }

    });

}
// ==============================
// LOGIN PASSWORD SHOW / HIDE
// ==============================

const loginPassword = document.getElementById("loginPassword");
const toggleLoginPassword = document.getElementById("toggleLoginPassword");

if (loginPassword && toggleLoginPassword) {

    toggleLoginPassword.addEventListener("click", function () {

        const icon = this.querySelector("i");

        if (loginPassword.type === "password") {

            loginPassword.type = "text";
            icon.classList.remove("bi-eye-slash");
            icon.classList.add("bi-eye");

        } else {

            loginPassword.type = "password";
            icon.classList.remove("bi-eye");
            icon.classList.add("bi-eye-slash");

        }

    });

}
// ================================
// Dashboard JavaScript
// ================================

// Welcome Message

window.addEventListener("load", function(){

    console.log("Dashboard Loaded Successfully");

});

// Smooth Card Animation

const cards = document.querySelectorAll(".card");

cards.forEach(card => {

    card.addEventListener("mouseenter", () => {

        card.style.transition = "0.3s";

    });

});

// Highlight Active Navbar

const currentPage = window.location.pathname;

document.querySelectorAll(".nav-link").forEach(link => {

    if(link.getAttribute("href") === currentPage){

        link.classList.add("active");

    }

});