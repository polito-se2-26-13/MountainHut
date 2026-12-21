// the courses in the order they are served, the dishes of a menu are shown that way on /meals and in the booking page
const COURSE_ORDER = ['APPETIZER', 'FIRST_COURSE', 'MAIN_COURSE', 'SINGLE_COURSE', 'SIDE_DISH', 'SNACK', 'DESSERT', 'COFFEE', 'NON_ALCOHOLIC_DRINK', 'ALCOHOLIC_DRINK']

// a category not in the list goes last
export const courseRank = (category) => (COURSE_ORDER.indexOf(category) + 1) || COURSE_ORDER.length + 1
