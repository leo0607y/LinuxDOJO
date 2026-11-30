/* Copyright (c) 2026 leo0607y */
import Masthead from '../../components/Masthead.jsx';
import styles from './course.module.css';

export default function CourseLayout({ children }) {
  return (
    <div className={styles.shell}>
      <a className={styles.skip} href="#main">本文へ移動</a>
      <Masthead />
      <main id="main" className={styles.main}>{children}</main>
    </div>
  );
}
